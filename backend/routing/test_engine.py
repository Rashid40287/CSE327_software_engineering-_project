"""Session 2 tests: Dijkstra, Decorator, Adapter, RouteService."""

from types import SimpleNamespace

from django.core.management import call_command
from django.test import SimpleTestCase, TestCase

from campus.models import Node, Obstacle
from campus.services.obstacle_service import ObstacleService
from routing.adapters import MobilityProfileAdapter, RouteResultAdapter
from routing.finders import DijkstraPathFinder, LoggingPathFinder, PathFinder, TimingPathFinder
from routing.graph import GraphBuilder
from routing.service import RouteRequest, RouteRequestError, RouteService
from routing.tests import fake_path


class DijkstraTests(SimpleTestCase):
    def graph(self):
        return GraphBuilder().from_paths([
            fake_path(1, 1, 2, dist=5), fake_path(2, 2, 3, dist=5),
            fake_path(3, 1, 3, dist=20), fake_path(4, 3, 4, dist=1, bidir=False),
        ]).build()

    def test_shortest_path(self):
        edges = DijkstraPathFinder().find(self.graph(), 1, 3)
        self.assertEqual([e.path.id for e in edges], [1, 2])

    def test_reverse_traversal_is_marked(self):
        edges = DijkstraPathFinder().find(self.graph(), 3, 1)
        self.assertEqual([e.path.id for e in edges], [2, 1])
        self.assertTrue(all(e.reversed for e in edges))

    def test_one_way_path_unreachable_backwards(self):
        self.assertIsNone(DijkstraPathFinder().find(self.graph(), 4, 1))

    def test_same_start_and_end(self):
        self.assertEqual(DijkstraPathFinder().find(self.graph(), 2, 2), [])


class DecoratorTests(SimpleTestCase):
    def test_decorators_are_path_finders_and_stackable(self):
        timing = TimingPathFinder(DijkstraPathFinder())
        finder = LoggingPathFinder(timing)
        self.assertIsInstance(finder, PathFinder)
        g = GraphBuilder().from_paths([fake_path(1, 1, 2)]).build()
        with self.assertLogs("accesspath.routing", level="INFO"):
            edges = finder.find(g, 1, 2)
        self.assertEqual(len(edges), 1)            # behaviour unchanged
        self.assertIsNotNone(timing.last_duration_ms)  # extra behaviour added

    def test_timing_warns_over_budget(self):
        class Slow(PathFinder):
            def find(self, graph, s, e):
                import time; time.sleep(0.01); return []
        with self.assertLogs("accesspath.routing", level="WARNING"):
            TimingPathFinder(Slow(), budget_ms=1).find(None, 1, 2)


class AdapterTests(SimpleTestCase):
    def test_guest_has_no_needs(self):
        r = MobilityProfileAdapter(None).to_route_request(1, 2)
        self.assertEqual((r.avoid_stairs, r.avoid_steep_ramps, r.requires_wheelchair_access), (False, False, False))

    def test_profile_and_overrides(self):
        profile = SimpleNamespace(avoid_stairs=True, avoid_steep_ramps=True, requires_wheelchair_access=False)
        r = MobilityProfileAdapter(profile).to_route_request("5", "6", {"avoid_steep_ramps": False})
        self.assertEqual((r.start_node_id, r.avoid_stairs, r.avoid_steep_ramps), (5, True, False))
        self.assertTrue(profile.avoid_steep_ramps)  # saved profile not changed

    def test_wheelchair_implies_step_free(self):
        r = MobilityProfileAdapter(None).to_route_request(1, 2, {"requires_wheelchair_access": True})
        self.assertTrue(r.avoid_stairs)


class RouteServiceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def n(self, name):
        return Node.objects.get(name=name).id

    def route(self, dest, **needs):
        return RouteService().calculate_route(RouteRequest(self.n("Central Plaza"), self.n(dest), **needs))

    def test_shortest_may_use_stairs(self):
        r = self.route("SAC 310")
        self.assertTrue(r.found)
        self.assertIn("stairs", {p.path_type for s in r.segments for p in s.paths})

    def test_step_free_uses_lift_a_not_broken_lift_b(self):
        r = self.route("SAC 310", avoid_stairs=True)
        types = [p.path_type for s in r.segments for p in s.paths]
        self.assertNotIn("stairs", types)
        lifts = {p.lift.name for s in r.segments for p in s.paths if p.path_type == "lift"}
        self.assertEqual(lifts, {"SAC Lift A"})

    def test_segments_follow_floors_and_merge_lift_ride(self):
        r = self.route("SAC 310", avoid_stairs=True)
        self.assertEqual([s.map_layer.name for s in r.segments], ["Campus overview", "SAC Floor 1", "SAC Floor 3"])
        all_dirs = [d for s in r.segments for d in s.directions]
        self.assertIn("Take SAC Lift A to SAC Floor 3.", all_dirs)
        self.assertEqual(all_dirs[-1], "You have arrived.")

    def test_no_route_lists_closures(self):
        r = self.route("NAC 210", avoid_stairs=True, avoid_steep_ramps=True)
        self.assertFalse(r.found)
        self.assertTrue(r.message)
        self.assertEqual(len(r.effective_obstacles), 1)

    def test_resolving_lift_b_obstacle_reopens_it(self):
        blocked_before = ObstacleService().blocked_path_ids()
        Obstacle.objects.update(status=Obstacle.Status.RESOLVED)
        self.assertTrue(blocked_before)
        self.assertEqual(ObstacleService().blocked_path_ids(), set())

    def test_unknown_node(self):
        with self.assertRaises(RouteRequestError):
            RouteService().calculate_route(RouteRequest(999999, 1))

    def test_result_adapter_json_shape(self):
        data = RouteResultAdapter.to_dict(self.route("SAC 310", avoid_stairs=True))
        self.assertTrue(data["found"])
        seg = data["segments"][-1]
        self.assertEqual(seg["layer"]["name"], "SAC Floor 3")
        self.assertEqual(seg["points"][-1]["name"], "SAC 310")
        self.assertTrue(all({"x", "y", "node_id"} <= set(p) for p in seg["points"]))
