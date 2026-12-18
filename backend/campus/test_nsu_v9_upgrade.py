"""Approval geometry and migration regression checks, using the original v11 map."""
import json
import tempfile
import xml.etree.ElementTree as ET
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from accounts.models import FavouritePlace, ObstacleReport, SavedRoute
from campus.management.commands.import_nsu_v7 import DATA, load_source
from campus.models import MapLayer, Node, Obstacle, Path, Lift
from campus.map_revision import FLOOR2_NAME, OLD_V12_VERSION, digest, source_svg_name
from campus.nsu_v9_upgrade import OLD_VERSION, NEW_VERSION, edge_key, renamed


class ApprovedGeometryTests(TestCase):
    def test_floor2_boundaries_and_entry_points(self):
        root = ET.parse(DATA / FLOOR2_NAME).getroot()
        rects = {e.get("id"):e for e in root.iter() if e.tag.endswith("}rect") and e.get("id")}
        def x(key): return float(rects[key].get("x"))
        def right(key): return x(key) + float(rects[key].get("width"))
        _, nodes, _ = load_source()
        self.assertEqual(right("F2-NAC-201"),453)
        self.assertEqual(x("F2-SAC-204"),537)
        for i in range(202, 211):
            key = f"F2-NAC-{i}"
            self.assertEqual(right(key),right("F2-NAC-201"))
            self.assertEqual(nodes[key]["x"],433)
        for i in range(205, 215):
            key = f"F2-SAC-{i}"
            self.assertEqual(x(key),x("F2-SAC-204"))
            self.assertEqual(nodes[key]["x"],557)
        for key, px in (("F2-NAC-PLAZA-ENTRY",423),("F2-SAC-PLAZA-ENTRY",567)):
            self.assertEqual((nodes[key]["x"],nodes[key]["y"]),(px,481))
        for i in (1,2):
            stair = rects[f"F2-SAC-STAIR-{i}"]
            self.assertEqual((float(stair.get("width")),float(stair.get("height"))),(51,15))
        self.assertEqual(root.get("viewBox"), "0 0 1000 1200")


class UpgradeV11Tests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.override = override_settings(MEDIA_ROOT=cls.temp.name)
        cls.override.enable()
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls.override.disable()
        cls.temp.cleanup()

    @classmethod
    def setUpTestData(cls):
        cls.old_graph = json.loads((DATA / "v11_baseline_graph.json").read_text())
        old_nodes = {n["id"]: n for n in cls.old_graph["nodes"]}
        # Synthetic stale SVG fixture. Real v11 media upgrade is verified
        # separately with the original v11 archive, not distributed in v13.
        old_svgs = {f"floor{i}": (DATA / source_svg_name(i)).read_bytes() for i in (1,2,3)}
        old_svgs["floor2"] = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 1200"><!-- stale test fixture --></svg>'
        cls.legacy_hash_patch = patch("campus.nsu_v9_upgrade.legacy_floor2_hash", return_value=digest(old_svgs["floor2"]))
        cls.legacy_hash_patch.start()
        cls.addClassCleanup(cls.legacy_hash_patch.stop)
        module = "campus.management.commands.import_nsu_v7"
        with patch(module + ".VERSION", OLD_VERSION), patch(module + ".load_source",
                return_value=(cls.old_graph, old_nodes, old_svgs)):
            call_command("import_nsu_v7", verbosity=0)
        cls.student = get_user_model().objects.get(username="student")
        cls.admin = get_user_model().objects.get(username="admin")

    def test_upgrade_preserves_user_and_physical_path_identity(self):
        old_ids = dict(Node.objects.values_list("external_id","pk"))
        old_path_ids = dict(Path.objects.values_list("external_id","pk"))
        old_layers = dict(MapLayer.objects.values_list("level_number","pk"))
        lift_ids = list(Lift.objects.values_list("pk",flat=True))
        room = Node.objects.get(external_id="F2-SAC-205")
        room.name = "Staff room label"
        room.save(update_fields=["name"])
        f = FavouritePlace.objects.create(user=self.student, node=room,label="My class")
        saved = SavedRoute.objects.create(user=self.student,start_node=room,
                                        end_node_id=old_ids["F2-NAC-202"],label="Class trip")
        old_key = "DOOR-F2-PLAZA-STAIR-SAC|F2-H37"
        p = Path.objects.get(external_id=old_key)
        obstacle = Obstacle.objects.create(path=p,created_by=self.admin,obstacle_type="corridor_closed")
        report = ObstacleReport.objects.create(reporter=self.student,path=p,description="Test report")
        call_command("seed_pilot", verbosity=0)
        call_command("seed_pilot", verbosity=0)
        self.assertEqual(set(MapLayer.objects.values_list("map_version",flat=True)), {NEW_VERSION})
        self.assertEqual(dict(MapLayer.objects.values_list("level_number","pk")),old_layers)
        self.assertEqual(list(Lift.objects.values_list("pk",flat=True)),lift_ids)
        self.assertEqual((Node.objects.count(),Path.objects.count()),(597,642))
        room.refresh_from_db(); saved.refresh_from_db(); f.refresh_from_db()
        p.refresh_from_db(); obstacle.refresh_from_db(); report.refresh_from_db()
        self.assertEqual(room.name,"Staff room label")
        self.assertEqual((f.node_id,saved.start_node_id),(room.pk,room.pk))
        self.assertEqual(p.external_id,"DOOR-F2-PLAZA-STAIR-SAC|F2-H36")
        self.assertEqual((obstacle.path_id,report.path_id),(p.pk,p.pk))
        graph, source, svgs = load_source()
        for key, pk in old_ids.items():
            self.assertEqual(Node.objects.get(external_id=renamed(key)).pk,pk)
        nodes = {n.external_id:n for n in Node.objects.all()}
        for k, n in source.items():
            self.assertAlmostEqual(float(nodes[k].x), n["x"], delta=.0051)
            self.assertAlmostEqual(float(nodes[k].y), n["y"], delta=.0051)
        paths = {p.external_id:p for p in Path.objects.all()}
        for e in self.old_graph["edges"]:
            self.assertEqual(paths[edge_key(renamed(e["source"]),renamed(e["target"]))].pk,
                             old_path_ids[edge_key(e["source"],e["target"])])
        for e in graph["edges"]:
            self.assertAlmostEqual(float(paths[edge_key(e["source"],e["target"])].routing_cost),e["weight"],places=4)
        for layer in MapLayer.objects.all():
            with layer.svg_file.open("rb") as fp:
                self.assertEqual(fp.read(),svgs[f"floor{layer.level_number}"])
        self.assertIn("NSU-Floor2-aligned", MapLayer.objects.get(level_number=2).svg_file.name)
        client=APIClient()
        request={"start_node_id":saved.start_node_id,"end_node_id":saved.end_node_id,"avoid_stairs":True}
        response=client.post("/api/routes/",request,format="json")
        self.assertEqual(response.status_code,200)
        self.assertTrue(response.json()["found"])

    def test_modified_geometry_refuses_before_writing(self):
        n=Node.objects.get(external_id="F2-NAC-202")
        n.x += 1; n.save(update_fields=["x"])
        svg=MapLayer.objects.get(level_number=2).svg_file.name
        with self.assertRaisesMessage(CommandError,"Custom node geometry"):
            call_command("seed_pilot",verbosity=0)
        self.assertEqual(set(MapLayer.objects.values_list("map_version",flat=True)),{OLD_VERSION})
        self.assertEqual(MapLayer.objects.get(level_number=2).svg_file.name,svg)
        self.assertEqual(Node.objects.get(pk=n.pk).x,n.x)

    def test_surveyed_changed_path_refuses(self):
        p=Path.objects.get(external_id="DOOR-F2-NAC-203|F2-H8")
        p.accessibility_verified=True
        p.save(update_fields=["accessibility_verified"])
        with self.assertRaisesMessage(CommandError,"Surveyed path would move"):
            call_command("seed_pilot",verbosity=0)
        self.assertEqual(set(MapLayer.objects.values_list("map_version",flat=True)),{OLD_VERSION})
        self.assertTrue(Path.objects.get(pk=p.pk).accessibility_verified)


class CurrentMapIntegrityTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.override = override_settings(MEDIA_ROOT=cls.temp.name)
        cls.override.enable()
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls.override.disable()
        cls.temp.cleanup()

    @classmethod
    def setUpTestData(cls):
        call_command("seed_pilot", verbosity=0)

    def assert_active_approved(self):
        layer = MapLayer.objects.get(level_number=2)
        self.assertEqual(layer.map_version, NEW_VERSION)
        self.assertIn("NSU-Floor2-aligned", layer.svg_file.name)
        with layer.svg_file.open("rb") as fp:
            self.assertEqual(fp.read(), (DATA / FLOOR2_NAME).read_bytes())
        api = APIClient().get(f"/api/layers/{layer.pk}/").json()
        self.assertIn("NSU-Floor2-aligned", api["svg_url"])
        self.assertEqual(next(n for n in api["nodes"] if n["external_id"]=="F2-NAC-202")["x"],433)
        self.assertEqual(next(n for n in api["nodes"] if n["external_id"]=="F2-SAC-214")["x"],557)

    def test_fresh_approved_asset_and_idempotent_check(self):
        self.assert_active_approved()
        count = SavedRoute.objects.count()
        call_command("seed_pilot",verbosity=0)
        self.assert_active_approved()
        self.assertEqual(SavedRoute.objects.count(),count)

    def test_v12_known_stale_media_relinked(self):
        from django.core.files.base import ContentFile
        layer=MapLayer.objects.get(level_number=2)
        stale=b'<svg xmlns="http://www.w3.org/2000/svg"><!-- stale test --></svg>'
        layer.svg_file.save("nsu_v9_floor2.svg",ContentFile(stale))
        MapLayer.objects.update(map_version=OLD_V12_VERSION)
        saved_ids=list(SavedRoute.objects.values_list("pk",flat=True))
        with patch("campus.nsu_v9_upgrade.legacy_floor2_hash",return_value=digest(stale)):
            call_command("seed_pilot",verbosity=0)
        self.assert_active_approved()
        self.assertEqual(list(SavedRoute.objects.values_list("pk",flat=True)),saved_ids)

    def test_v12_correct_bytes_old_filename_relinked(self):
        from django.core.files.base import ContentFile
        layer=MapLayer.objects.get(level_number=2)
        layer.svg_file.save("nsu_v9_floor2.svg",ContentFile((DATA/FLOOR2_NAME).read_bytes()))
        MapLayer.objects.update(map_version=OLD_V12_VERSION)
        call_command("seed_pilot",verbosity=0)
        self.assert_active_approved()

    def test_current_missing_media_recreated(self):
        MapLayer.objects.filter(level_number=2).update(svg_file="maps/missing-floor2.svg")
        call_command("seed_pilot",verbosity=0)
        self.assert_active_approved()

    def test_current_unknown_custom_media_refused(self):
        from django.core.files.base import ContentFile
        layer=MapLayer.objects.get(level_number=2)
        layer.svg_file.save("custom-map.svg",ContentFile(b"<svg><!-- custom --></svg>"))
        with self.assertRaisesMessage(CommandError,"unknown custom SVG"):
            call_command("seed_pilot",verbosity=0)
        layer.refresh_from_db()
        self.assertIn("custom-map",layer.svg_file.name)

    def test_current_stale_graph_refused(self):
        Node.objects.filter(external_id="F2-NAC-202").update(x=405)
        with self.assertRaisesMessage(CommandError,"routing geometry differs"):
            call_command("seed_pilot",verbosity=0)
