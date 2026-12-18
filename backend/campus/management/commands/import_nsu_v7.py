"""Import the source v7 SVGs and undirected graph into Django, without guessing measurements."""
import json
import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path as FilePath

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from campus.map_revision import PREVIOUS_GROUND
from campus.models import Building, Lift, MapLayer, Node, Path
from campus.nsu_v9_upgrade import NEW_VERSION, OLD_VERSION, upgrade, ensure_approved_floor2
from campus.map_revision import (FLOOR2_SHA, GRAPH_SHA, OLD_V12_VERSION, source_svg_name, media_svg_name, digest)

DATA = FilePath(__file__).resolve().parents[2] / "map_data" / "nsu_v7"
VERSION = NEW_VERSION
FLOORS = {"floor1": (1, "Ground Floor"), "floor2": (2, "Floor 2"), "floor3": (3, "Floor 3")}
SHARED = {"F3-GARDEN", "F3-BRIDGE", "F2-PLAZA", "F2-UPPER-PLAZA"}
LIFT_RE = re.compile(r"F[123]-(NAC|SAC)-LIFT-([12][AB])$")
P_TYPES = {"walk": "corridor", "interior": "corridor", "threshold": "door", "lift": "lift", "stair": "stairs"}
N_TYPES = {"hallway": "junction", "door": "door_threshold", "room": "room", "lift": "lift_stop", "stair": "stair_landing"}


def load_source():
    """Validate before any writes; preserve source coordinates and edge semantics."""
    graph_bytes = (DATA / "nav_graph.json").read_bytes()
    if digest(graph_bytes) != GRAPH_SHA:
        raise ValueError("Approved navigation graph checksum mismatch")
    graph = json.loads(graph_bytes)
    if graph["version"] != 7 or graph["directed"] is not False or graph["viewBox"] != [0, 0, 1000, 1200]:
        raise ValueError("Unexpected source graph version, directionality, or canvas")
    svgs = {}
    for floor in FLOORS:
        data = (DATA / source_svg_name(floor)).read_bytes()
        if floor == "floor2" and digest(data) != FLOOR2_SHA:
            raise ValueError("NSU-Floor2-aligned.svg is not the approved file")
        if ET.fromstring(data).get("viewBox") != "0 0 1000 1200":
            raise ValueError(f"SVG canvas mismatch: {floor}")
        svgs[floor] = data
    nodes = {n["id"]: n for n in graph["nodes"]}
    if len(nodes) != len(graph["nodes"]):
        raise ValueError("Duplicate node IDs")
    for k, n in nodes.items():
        if n["floor"] not in FLOORS or n["type"] not in N_TYPES or not k.startswith(("F", "DOOR-F")):
            raise ValueError(f"Invalid node: {k}")
        if not (0 <= n["x"] <= 1000 and 0 <= n["y"] <= 1200):
            raise ValueError(f"Node outside SVG: {k}")
        if n["type"] == "lift" and not LIFT_RE.fullmatch(k):
            raise ValueError(f"Invalid lift stop: {k}")
    seen = set()
    for e in graph["edges"]:
        a, b = e["source"], e["target"]
        key = tuple(sorted((a, b)))
        if a not in nodes or b not in nodes or a == b or key in seen:
            raise ValueError(f"Invalid/duplicate edge: {a} / {b}")
        seen.add(key)
        if e["type"] not in P_TYPES or not math.isfinite(e["weight"]) or e["weight"] < 0 or type(e["step_free"]) is not bool:
            raise ValueError(f"Invalid edge metadata: {key}")
        cross = nodes[a]["floor"] != nodes[b]["floor"]
        if cross != (e["type"] in ("lift", "stair")):
            raise ValueError(f"Unexpected floor connection: {key}")
        if e["type"] == "lift" and (not LIFT_RE.fullmatch(a) or not LIFT_RE.fullmatch(b) or a[3:] != b[3:]):
            raise ValueError(f"Lift changes cars: {key}")
    return graph, nodes, svgs


def display_name(n, nodes):
    key = n["id"]
    if key in ("F1-NAC-WC-2", "F1-SAC-WC-2"):
        return n["name"] + " (" + key[3:6] + " WC 2)"
    if n["type"] == "door":
        room = nodes.get(n.get("room"))
        return f"Door to {display_name(room, nodes)} ({key.split('DOOR-')[-1]})" if room else key
    if n["type"] == "hallway":
        return n.get("name") or f"Corridor {key}"
    short = re.sub(r"^F[123]-", "", key)
    if "WC" in short or short.startswith(("PRAYER-", "CLUB-OFFICE-", "STALL-", "ADMIN-")):
        return short.replace("-", " ")
    if n["type"] == "stair":
        return short.replace("-", " ").title().replace("Nac", "NAC").replace("Sac", "SAC")
    return " ".join(n.get("name", short.replace("-", " ")).split())


@transaction.atomic
def refresh_ground(source, svg):
    layer = MapLayer.objects.select_for_update().order_by("pk").get(level_number=1)
    with layer.svg_file.open("rb") as fp:
        previous = digest(fp.read())
    if previous == PREVIOUS_GROUND:
        layer.svg_file.save("nsu_ground_lounges.svg", ContentFile(svg))
    elif previous != digest(svg):
        raise CommandError("Custom ground plan detected. Review the lounge labels before updating.")
    for wing in ("NAC", "SAC"):
        key = f"F1-{wing}-WC-2"
        old = f"{wing} WC 2"
        for k, label in ((key, old), ("DOOR-"+key, f"Door to {old} ({key})")):
            Node.objects.filter(external_id=k, name=label).update(name=display_name(source[k],source))


class Command(BaseCommand):
    help = "Load the latest NSU map revision; safely upgrade original v11 maps or create a fresh install."

    def handle(self, *args, **options):
        try:
            graph, source, svgs = load_source()
        except (ValueError, KeyError, OSError, ET.ParseError) as exc:
            raise CommandError(f"Invalid v7 source: {exc}") from exc
        if MapLayer.objects.exists() or Node.objects.exists() or Path.objects.exists() or Lift.objects.exists():
            if MapLayer.objects.count() == 3 and (
                MapLayer.objects.filter(map_version=VERSION).count() == 3
                or MapLayer.objects.filter(map_version=OLD_V12_VERSION).count() == 3
            ):
                changed = ensure_approved_floor2(DATA, graph, source, svgs)
                refresh_ground(source,svgs["floor1"])
                action = "installed/relinked" if changed else "verified"
                self.stdout.write(self.style.SUCCESS(f"NSU-Floor2-aligned.svg {action}; approved map + routing geometry verified."))
                return
            if MapLayer.objects.count() == 3 and MapLayer.objects.filter(map_version=OLD_VERSION).count() == 3:
                moved, paths = upgrade(DATA, graph, source, svgs)
                refresh_ground(source,svgs["floor1"])
                self.stdout.write(self.style.SUCCESS(f"NSU Floor 2 updated: {moved} moved nodes, {paths} updated paths. "
                                                      "Database IDs and user records preserved."))
                return
            raise CommandError("Existing non-v11 maps detected. Back up the database and media; use a fresh v13 install. "
                               "Legacy saved routes and obstacle reports cannot safely be mapped automatically.")
        written = []
        try:
            with transaction.atomic():
                complex_, _ = Building.objects.get_or_create(code="NSU", defaults={"name": "NSU campus (unified floors)"})
                wings = {k: Building.objects.get_or_create(code=k, defaults={"name": name})[0]
                         for k, name in [("NAC", "North Academic Building"), ("SAC", "South Academic Building")]}
                layers = {}
                for floor, (level, label) in FLOORS.items():
                    layer = MapLayer.objects.create(building=complex_, layer_type="floor", level_number=level, name=label,
                                                    canvas_width=1000, canvas_height=1200, map_version=VERSION)
                    layer.svg_file.save(media_svg_name(floor), ContentFile(svgs[floor]), save=True)
                    written.append((layer.svg_file.storage, layer.svg_file.name))
                    with layer.svg_file.open("rb") as fp:
                        if fp.read() != svgs[floor]:
                            raise CommandError(f"Stored SVG differs from source: {floor}")
                    layers[floor] = layer
                lifts = {(wing, car): Lift.objects.create(building=bld, name=f"{wing} Lift {car}")
                         for wing, bld in wings.items() for car in ("1A", "1B", "2A", "2B")}
                rows = []
                for k, n in source.items():
                    match = LIFT_RE.fullmatch(k)
                    parts = k.removeprefix("DOOR-").split("-")
                    wing = parts[1] if parts[1] in ("NAC", "SAC", "ADMIN") else ""
                    typ = N_TYPES[n["type"]]
                    if typ == "room" and ("ENTRANCE" in k or "GATE" in k):
                        typ = "entrance"
                    rows.append(Node(map_layer=layers[n["floor"]], external_id=k, name=display_name(n, source),
                                     wing=wing, node_type=typ, x=n["x"], y=n["y"],
                                     is_searchable=n["type"] in ("room", "lift", "stair") or k in SHARED,
                                     lift=lifts[match.groups()] if match else None))
                Node.objects.bulk_create(rows)
                nodes = {n.external_id: n for n in Node.objects.filter(external_id__in=source)}
                paths = []
                for e in graph["edges"]:
                    a, b = e["source"], e["target"]
                    match = LIFT_RE.fullmatch(a) if e["type"] == "lift" else None
                    paths.append(Path(external_id="|".join(sorted((a,b))), from_node=nodes[a], to_node=nodes[b],
                                      path_type=P_TYPES[e["type"]], routing_cost=e["weight"], distance_m=None,
                                      step_free=e["step_free"], is_bidirectional=True, accessibility_verified=False,
                                      lift=lifts[match.groups()] if match else None))
                Path.objects.bulk_create(paths)
                self.create_demo_accounts(nodes, lifts)
        except Exception:
            for storage, name in written:
                storage.delete(name)
            raise
        self.stdout.write(self.style.SUCCESS(f"NSU aligned revision installed: {len(layers)} maps, {len(nodes)} nodes, "
                                             f"{len(paths)} paths, {len(lifts)} lift cars. No measured distance or accessibility claims."))

    @staticmethod
    def create_demo_accounts(nodes, lifts):
        """Keep development presentation accounts; never install a fake active closure."""
        from accounts.models import FavouritePlace, MobilityProfile, ObstacleReport, SavedRoute, UserProfile
        User = get_user_model()
        for username, email, name, password, staff in (
            ("admin", "admin@northsouth.edu", "Facility Admin", "admin12345", True),
            ("student", "student@northsouth.edu", "Demo Student", "student12345", False),
            ("rafi", "rafi.ahmed@northsouth.edu", "Rafi Ahmed", "student12345", False),
        ):
            u, created = User.objects.get_or_create(username=username, defaults={"email":email, "is_staff":staff, "is_superuser":staff})
            if created:
                u.set_password(password)
                u.save()
                UserProfile.objects.create(user=u, full_name=name)
                if not staff:
                    MobilityProfile.objects.create(user=u, avoid_stairs=True)
                    if username == "student":
                        FavouritePlace.objects.create(user=u, node=nodes["F2-LIBRARY"], label="Central Library")
                        SavedRoute.objects.create(user=u, start_node=nodes["F1-INFO-DESK"], end_node=nodes["F3-NAC-311"],
                                                  label="Information desk to NAC 311")
                    else:
                        ObstacleReport.objects.create(reporter=u, lift=lifts[("NAC","1A")],
                            description="DEMO ONLY: example pending lift maintenance report (not a real closure).")
