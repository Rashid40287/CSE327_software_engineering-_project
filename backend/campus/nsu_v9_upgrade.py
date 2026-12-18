"""Non-destructive v11 -> aligned revision map update, preserving physical node/path identities."""
import hashlib
import json
from decimal import Decimal

from django.core.files.base import ContentFile
from django.core.management.base import CommandError
from django.db import transaction

from campus.map_revision import PREVIOUS_GROUND
from campus.models import MapLayer, Node, Path
from campus.map_revision import ALIGNED_VERSION, FLOOR2_NAME, FLOOR2_SHA, OLD_V12_VERSION, STAIR_ONLY_SHA, digest

OLD_VERSION = "nsu-v7"
NEW_VERSION = ALIGNED_VERSION
# The generator's ordering swapped these hallway IDs, not their physical roles.
SWAP = {"F2-H36": "F2-H37", "F2-H37": "F2-H36"}


def renamed(key):
    return SWAP.get(key, key)


def edge_key(a, b):
    return "|".join(sorted((a, b)))


def decimal(value, places):
    return Decimal(str(value)).quantize(Decimal(places))


def legacy_floor2_hash(data):
    return (data / "v11_floor2.sha256").read_text().split()[0]


def upgrade(data, graph, source, svgs):
    """Run offline with the original v11 database/media backed up.

    The graph has equivalent physical topology after undoing the two hallway
    ID swaps. Preserve every database primary key (and thus user references).
    Refuse modified geometry rather than overwriting custom survey data.
    """
    old = json.loads((data / "v11_baseline_graph.json").read_text(encoding="utf-8"))
    old_nodes = {n["id"]: n for n in old["nodes"]}
    old_edges = {edge_key(e["source"], e["target"]): e for e in old["edges"]}
    new_edges = {edge_key(e["source"], e["target"]): e for e in graph["edges"]}
    if ({renamed(k) for k in old_nodes} != set(source) or
            {edge_key(renamed(e["source"]), renamed(e["target"])) for e in old_edges.values()} != set(new_edges)):
        raise CommandError("Unsupported map topology change; upgrade refused.")
    written = None
    try:
        with transaction.atomic():
            layers = {l.level_number: l for l in MapLayer.objects.select_for_update().order_by("pk")}
            if set(layers) != {1, 2, 3} or any(
                l.map_version != OLD_VERSION or l.layer_type != "floor" or
                l.canvas_width != 1000 or l.canvas_height != 1200 for l in layers.values()
            ) or MapLayer.objects.count() != 3:
                raise CommandError("Expected three unmodified v11 floor layers.")
            for level, layer in layers.items():
                expected = (legacy_floor2_hash(data) if level == 2
                            else hashlib.sha256(svgs[f"floor{level}"]).hexdigest())
                try:
                    with layer.svg_file.open("rb") as f:
                        actual = hashlib.sha256(f.read()).hexdigest()
                except (OSError, ValueError) as exc:
                    raise CommandError("Missing v11 SVG; restore database and media backup.") from exc
                if actual != expected and not (level == 1 and actual == PREVIOUS_GROUND):
                    raise CommandError(f"Floor {level} SVG has changed; automatic upgrade refused.")
            nodes = {n.external_id: n for n in Node.objects.select_for_update()}
            paths = {p.external_id: p for p in Path.objects.select_for_update()}
            if (set(nodes) != set(old_nodes) or set(paths) != set(old_edges) or
                    Node.objects.count() != len(old_nodes) or Path.objects.count() != len(old_edges)):
                raise CommandError("Custom nodes or paths detected; automatic upgrade refused.")
            moved = set()
            node_rows = []
            for k, prev in old_nodes.items():
                row, new = nodes[k], source[renamed(k)]
                if (row.map_layer_id != layers[int(prev["floor"][-1])].pk or
                        row.x != decimal(prev["x"], ".01") or row.y != decimal(prev["y"], ".01")):
                    raise CommandError(f"Custom node geometry: {k}; upgrade refused.")
                x, y = decimal(new["x"], ".01"), decimal(new["y"], ".01")
                if (row.x, row.y) != (x, y):
                    moved.add(k)
                if k in SWAP or k in moved:
                    if k in SWAP and row.name == f"Corridor {k}":
                        row.name = f"Corridor {renamed(k)}"
                    row.x, row.y, row.external_id = x, y, renamed(k)
                    node_rows.append(row)
            path_rows = []
            renamed_paths = []
            for k, prev in old_edges.items():
                row = paths[k]
                if (set((row.from_node_id, row.to_node_id)) !=
                        {nodes[prev["source"]].pk, nodes[prev["target"]].pk} or
                        row.routing_cost != decimal(prev["weight"], ".0001")):
                    raise CommandError(f"Custom path geometry/cost: {k}; upgrade refused.")
                new_key = edge_key(renamed(prev["source"]), renamed(prev["target"]))
                new = new_edges[new_key]
                if (prev["type"], prev["step_free"]) != (new["type"], new["step_free"]):
                    raise CommandError(f"Unexpected source path semantics: {k}")
                cost = decimal(new["weight"], ".0001")
                if (prev["source"] in moved or prev["target"] in moved or cost != row.routing_cost):
                    if (row.accessibility_verified or row.distance_m is not None or
                            row.slope_percent is not None or row.clear_width_mm is not None):
                        raise CommandError(f"Surveyed path would move: {k}; upgrade refused.")
                if new_key != k or cost != row.routing_cost:
                    row.external_id, row.routing_cost = new_key, cost
                    path_rows.append(row)
                    if new_key != k:
                        renamed_paths.append(row.pk)
            # Vacate unique external IDs before swapping; PKs and foreign keys remain unchanged.
            Node.objects.filter(pk__in=[nodes[k].pk for k in SWAP]).update(external_id=None)
            Path.objects.filter(pk__in=renamed_paths).update(external_id=None)
            Node.objects.bulk_update(node_rows, ["external_id", "x", "y", "name"])
            Path.objects.bulk_update(path_rows, ["external_id", "routing_cost"])
            floor2 = layers[2]
            floor2.svg_file.save(FLOOR2_NAME, ContentFile(svgs["floor2"]), save=False)
            written = (floor2.svg_file.storage, floor2.svg_file.name)
            with floor2.svg_file.open("rb") as fp:
                if digest(fp.read()) != FLOOR2_SHA:
                    raise CommandError("Approved Floor 2 could not be verified in active media.")
            floor2.save(update_fields=["svg_file"])
            MapLayer.objects.filter(pk__in=[l.pk for l in layers.values()]).update(map_version=NEW_VERSION)
    except Exception:
        if written:
            written[0].delete(written[1])
        raise
    return len(moved), len(path_rows)


def ensure_approved_floor2(data, graph, source, svgs):
    """Check existing v12/v13 geometry and ensure the live file is the approved asset.

    Never trust only the database revision marker. Known stale/missing images
    can be relinked without touching user references. Unknown custom SVGs or
    mismatched geometry are refused instead of silently overwritten.
    """
    written = None
    try:
        with transaction.atomic():
            layers = {l.level_number: l for l in MapLayer.objects.select_for_update().order_by("pk")}
            if set(layers) != {1, 2, 3} or MapLayer.objects.count() != 3 or any(
                l.map_version not in (NEW_VERSION, OLD_V12_VERSION)
                or l.layer_type != "floor" or l.canvas_width != 1000 or l.canvas_height != 1200
                for l in layers.values()
            ):
                raise CommandError("Unexpected existing map layers. Back up database and media; use a fresh v13 folder.")
            floor2 = layers[2]
            # Check every source node on Floor 2 and every route edge touching
            # it, including inter-floor transfer links. Keep surveyed/admin
            # metadata and obstacles; only verify coordinates, endpoint IDs
            # and routing costs.
            nodes = {n.external_id: n for n in Node.objects.select_for_update().filter(external_id__in=source)}
            for key, n in source.items():
                if n["floor"] != "floor2":
                    continue
                actual = nodes.get(key)
                if (actual is None or actual.map_layer_id != floor2.pk
                    or actual.x != decimal(n["x"], ".01") or actual.y != decimal(n["y"], ".01")):
                    raise CommandError(f"Floor 2 routing geometry differs from approved graph: {key}. "
                                       "Back up database and media; use a fresh v13 install or review manual modifications.")
            paths = {p.external_id: p for p in Path.objects.select_for_update()
                     .filter(external_id__in=[edge_key(e["source"], e["target"]) for e in graph["edges"]])}
            for e in graph["edges"]:
                a, b = e["source"], e["target"]
                if "floor2" not in (source[a]["floor"], source[b]["floor"]):
                    continue
                key = edge_key(a, b)
                row = paths.get(key)
                if (a not in nodes or b not in nodes or row is None
                    or {row.from_node_id, row.to_node_id} != {nodes[a].pk, nodes[b].pk}
                    or row.routing_cost != decimal(e["weight"], ".0001")):
                    raise CommandError(f"Floor 2 route edge differs from approved graph: {key}. "
                                       "Back up database and media; use a fresh v13 install or review manual modifications.")
            actual_hash = None
            if floor2.svg_file:
                try:
                    with floor2.svg_file.open("rb") as fp:
                        actual_hash = digest(fp.read())
                except FileNotFoundError:
                    pass
            if actual_hash not in (None, FLOOR2_SHA, legacy_floor2_hash(data), STAIR_ONLY_SHA):
                raise CommandError("Floor 2 contains an unknown custom SVG. Back up database/media before reviewing it.")
            # A new filename prevents the browser or a copied v12 media folder
            # from continuing to serve the old filename. Keep prior media on disk.
            name = floor2.svg_file.name or ""
            relink = actual_hash != FLOOR2_SHA or not name.rsplit("/", 1)[-1].startswith("NSU-Floor2-aligned")
            if relink:
                floor2.svg_file.save(FLOOR2_NAME, ContentFile(svgs["floor2"]), save=False)
                written = (floor2.svg_file.storage, floor2.svg_file.name)
                floor2.save(update_fields=["svg_file"])
            # Validate the real stored bytes even when the revision already matches.
            with floor2.svg_file.open("rb") as fp:
                if digest(fp.read()) != FLOOR2_SHA:
                    raise CommandError("Approved Floor 2 could not be verified in active media.")
            MapLayer.objects.filter(pk__in=[l.pk for l in layers.values()]).exclude(map_version=NEW_VERSION).update(map_version=NEW_VERSION)
    except Exception:
        if written:
            written[0].delete(written[1])
        raise
    return relink
