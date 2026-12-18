"""Regression and exact-cost parity against the independent v7 source router."""
import heapq
import json
import tempfile
from collections import defaultdict
from pathlib import Path as FilePath

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from accounts.models import ObstacleReport, SavedRoute
from campus.management.commands.import_nsu_v7 import DATA, load_source
from campus.map_revision import source_svg_name
from campus.models import Lift, MapLayer, Node, Obstacle, Path
from campus.services.facade import facade
from campus.services.obstacle_service import ObstacleService
from routing.filters import StairFilter
from routing.graph import GraphBuilder
from routing.finders import DijkstraPathFinder


class ImportedV7Tests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.settings_override = override_settings(MEDIA_ROOT=cls.temp.name)
        cls.settings_override.enable()
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls.settings_override.disable()
        cls.temp.cleanup()

    @classmethod
    def setUpTestData(cls):
        call_command("import_nsu_v7", verbosity=0)
        cls.source, cls.source_nodes, _ = load_source()
        cls.ids = dict(Node.objects.values_list("external_id", "pk"))
        cls.admin = get_user_model().objects.get(username="admin")
        cls.student = get_user_model().objects.get(username="student")

    def route(self, a, b, **needs):
        return facade.plan_route(None, self.ids[a], self.ids[b], needs)

    def test_import_exact_counts_search_and_svg_api(self):
        self.assertEqual((MapLayer.objects.count(), Node.objects.count(), Path.objects.count(), Lift.objects.count()),
                         (3, 597, 642, 8))
        self.assertEqual(Node.objects.filter(is_searchable=True).count(), 178)
        self.assertEqual(Path.objects.filter(step_free=False).count(), 56)
        self.assertFalse(Path.objects.filter(accessibility_verified=True).exists())
        self.assertFalse(Path.objects.filter(distance_m__isnull=False).exists())
        client = APIClient()
        layers = client.get("/api/layers/").json()
        self.assertEqual([l["name"] for l in layers], ["Ground Floor", "Floor 2", "Floor 3"])
        for layer in layers:
            self.assertEqual(layer["canvas"], {"width":1000,"height":1200})
            # Django's test runner disables DEBUG media serving; verify storage bytes directly.
            layer_record = MapLayer.objects.get(pk=layer["id"])
            with layer_record.svg_file.open("rb") as fp:
                self.assertEqual(fp.read(), (DATA / source_svg_name(layer_record.level_number)).read_bytes())
            self.assertTrue(client.get(f"/api/layers/{layer['id']}/").json()["nodes"])
        self.assertEqual(client.get("/api/locations/?q=F3-NA-311").json()[0]["external_id"], "F3-NAC-311")
        self.assertEqual(client.get("/api/locations/?q=NAC%20311").json()[0]["external_id"], "F3-NAC-311")

    def test_idempotent_and_preserves_edits(self):
        n = Node.objects.get(external_id="F1-INFO-DESK")
        n.name = "Edited by staff"
        n.save()
        before = (n.pk, Path.objects.count(), SavedRoute.objects.count(), ObstacleReport.objects.count())
        call_command("import_nsu_v7", verbosity=0)
        n.refresh_from_db()
        self.assertEqual(n.name, "Edited by staff")
        self.assertEqual(before, (n.pk, Path.objects.count(), SavedRoute.objects.count(), ObstacleReport.objects.count()))

    def test_legacy_guard_does_not_delete_db(self):
        MapLayer.objects.update(map_version="")
        with self.assertRaises(CommandError):
            call_command("import_nsu_v7", verbosity=0)
        self.assertEqual(Node.objects.count(), 597)

    def test_route_api_coordinates_and_steps(self):
        r = self.route("F1-INFO-DESK", "F3-NAC-311", avoid_stairs=True)
        self.assertTrue(r["found"])
        self.assertIsNone(r["total_distance_m"])
        self.assertEqual(r["cost_unit"], "map_units")
        self.assertAlmostEqual(r["routing_cost"], 1049.4798, places=4)
        self.assertEqual([s["layer"]["level_number"] for s in r["segments"]], [1,3])
        self.assertEqual(r["segments"][0]["points"][0]["external_id"], "F1-INFO-DESK")
        self.assertEqual(r["segments"][-1]["points"][-1]["external_id"], "F3-NAC-311")
        self.assertIn("Take NAC Lift 1A to Floor 3.", r["segments"][0]["directions"])
        for seg in r["segments"]:
            for p in seg["points"]:
                original = self.source_nodes[p["external_id"]]
                self.assertAlmostEqual(p["x"], original["x"], delta=.0051)
                self.assertAlmostEqual(p["y"], original["y"], delta=.0051)
            path_ids = [pk for step in seg["steps"] for pk in step["path_ids"]]
            self.assertFalse(Path.objects.filter(pk__in=path_ids, step_free=False).exists())
        # Reverse traversal and a segment terminating directly at the lift stop
        reverse = self.route("F3-NAC-311", "F1-INFO-DESK", avoid_stairs=True)
        self.assertEqual(reverse["segments"][-1]["points"][-1]["external_id"], "F1-INFO-DESK")
        stop = self.route("F1-NAC-LIFT-1A", "F3-NAC-LIFT-1A", avoid_stairs=True)
        self.assertEqual(stop["segments"][-1]["points"][-1]["external_id"], "F3-NAC-LIFT-1A")

    def test_gym_and_verified_mode(self):
        self.assertTrue(self.route("F1-INFO-DESK", "F1-GYM")["found"])
        self.assertFalse(self.route("F1-INFO-DESK", "F1-GYM", avoid_stairs=True)["found"])
        self.assertFalse(self.route("F1-INFO-DESK", "F3-NAC-311", requires_wheelchair_access=True)["found"])

    def test_gallery_garden_and_lounge(self):
        for needs in ({}, {"avoid_stairs": True}):
            gallery = self.route("F2-NAC-211", "F2-AUDITORIUM-2", **needs)
            self.assertTrue(gallery["found"])
            self.assertIn("F2-UPPER-PLAZA", [p["external_id"] for s in gallery["segments"] for p in s["points"]])
            garden = self.route("F2-UPPER-PLAZA", "F3-GARDEN", **needs)
            self.assertTrue(garden["found"])
            self.assertEqual(garden["segments"][-1]["points"][-1]["external_id"], "F3-GARDEN")
            lounge = self.route("F1-INFO-DESK", "F1-PRAYER-NAC", **needs)
            self.assertTrue(lounge["found"])
            points = [p["external_id"] for s in lounge["segments"] for p in s["points"]]
            self.assertEqual(points[-4:], ["DOOR-F1-FEMALE-LOUNGE", "F1-FEMALE-LOUNGE", "DOOR-F1-PRAYER-NAC", "F1-PRAYER-NAC"])
        door_path = Path.objects.get(external_id="DOOR-F1-FEMALE-LOUNGE|F1-FEMALE-LOUNGE")
        Obstacle.objects.create(path=door_path, obstacle_type="door_locked", created_by=self.admin)
        for dest in ("F1-NAC-WC-2", "F1-PRAYER-NAC"):
            for needs in ({}, {"avoid_stairs": True}):
                self.assertFalse(self.route("F1-INFO-DESK", dest, **needs)["found"])

    def test_obstacle_pending_verify_resolve_and_saved_route(self):
        saved = SavedRoute.objects.get(user=self.student)
        first = facade.open_saved_route(self.student, saved)
        lift = Lift.objects.get(name="NAC Lift 1A")
        report = ObstacleReport.objects.get(lift=lift)
        self.assertEqual(report.status, "pending")
        self.assertIn("NAC Lift 1A", " ".join(d for s in first["segments"] for d in s["directions"]))
        verified = facade.verify_report(self.admin, report)
        report.refresh_from_db()
        self.assertEqual(report.status, "verified")
        second = facade.open_saved_route(self.student, saved)
        self.assertTrue(second["found"])
        self.assertNotIn("NAC Lift 1A", " ".join(d for s in second["segments"] for d in s["directions"]))
        closed = ObstacleService().blocked_path_ids()
        self.assertEqual(len(closed), 5)  # 2 rides + 3 doorway entries
        # No cross-floor step-free route remains when all lift cars are closed.
        for other in Lift.objects.exclude(pk=lift.pk):
            Obstacle.objects.create(lift=other, obstacle_type="lift_out_of_order", created_by=self.admin)
        no_route = facade.open_saved_route(self.student, saved)
        self.assertFalse(no_route["found"])
        self.assertEqual(no_route["start"]["external_id"], "F1-INFO-DESK")
        self.assertEqual(no_route["end"]["external_id"], "F3-NAC-311")
        facade.resolve_obstacle(self.admin, report.obstacle)
        self.assertTrue(facade.open_saved_route(self.student, saved)["found"])

    def test_all_destination_pair_cost_parity(self):
        """Compare all pairs with independent integer-precision Dijkstra over original JSON edges."""
        for step_free, expected_pairs in ((False, 15753), (True, 12090)):
            adj = defaultdict(list)
            for e in self.source["edges"]:
                if step_free and not e["step_free"]:
                    continue
                a, b, w = e["source"], e["target"], round(e["weight"] * 10000)
                adj[a].append((b, w)); adj[b].append((a, w))
            targets = [n["id"] for n in self.source["nodes"]
                       if (n["type"] in ("room","lift","stair") or n["id"] in ("F3-GARDEN","F3-BRIDGE","F2-PLAZA","F2-UPPER-PLAZA"))
                       and (not step_free or n.get("step_free", True))]
            imported = GraphBuilder().with_filters([StairFilter()] if step_free else []).build()
            finder = DijkstraPathFinder()
            pairs = 0
            # Run the actual app finder for every unordered pair.
            for i, a in enumerate(targets):
                distances = {a:0}; queue = [(0,a)]
                while queue:
                    cost, u = heapq.heappop(queue)
                    if cost != distances[u]: continue
                    for v, w in adj[u]:
                        new = cost+w
                        if new < distances.get(v, float("inf")):
                            distances[v] = new; heapq.heappush(queue,(new,v))
                for b in targets[i+1:]:
                    route = finder.find(imported, self.ids[a], self.ids[b])
                    self.assertIsNotNone(route, (a,b,step_free))
                    self.assertEqual(round(sum(e.cost for e in route)*10000), distances[b], (a,b,step_free))
                    pairs += 1
            self.assertEqual(pairs, expected_pairs)

    def test_lounge_washrooms(self):
        for wing, sex in (("NAC","Female"),("SAC","Male")):
            key=f"F1-{wing}-WC-2"
            self.assertEqual([n.external_id for n in facade.search_locations(sex+" Washroom")],[key])
            r=self.route("F1-INFO-DESK",key,avoid_stairs=True)
            self.assertTrue(r["found"])
            self.assertEqual(r["segments"][-1]["points"][-3]["external_id"],"F1-"+sex.upper()+"-LOUNGE")
