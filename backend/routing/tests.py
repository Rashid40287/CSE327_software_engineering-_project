"""
Session 1 tests: Singleton, Factory, Builder + obstacle/filter rules.
Run:  python manage.py test
"""

import threading
from collections import deque
from datetime import timedelta
from types import SimpleNamespace

from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone

from campus.models import Lift, Node, Obstacle, Path
from campus.services.obstacle_service import ObstacleService
from routing.config import RoutingConfig
from routing.factories import (
    PathFilterFactory,
    RoutingStrategyFactory,
    UnknownFilterError,
    UnknownRoutingModeError,
)
from routing.filters import AvailabilityFilter, ClearWidthFilter, RampSlopeFilter, StairFilter
from routing.graph import GraphBuilder
from routing.strategies import (
    ShortestRouteStrategy,
    StepFreeRouteStrategy,
    VerifiedWheelchairRouteStrategy,
)


def fake_path(id, a, b, path_type="corridor", dist=10, slope=None, width=None,
              verified=False, bidir=True):
    return SimpleNamespace(id=id, from_node_id=a, to_node_id=b, path_type=path_type,
                           distance_m=dist, slope_percent=slope, clear_width_mm=width,
                           accessibility_verified=verified, is_bidirectional=bidir)


def reachable(graph, start, goal):
    seen, queue = {start}, deque([start])
    while queue:
        cur = queue.popleft()
        if cur == goal:
            return True
        for e in graph.neighbours(cur):
            if e.to_node_id not in seen:
                seen.add(e.to_node_id)
                queue.append(e.to_node_id)
    return False


# --------------------------------------------------------------------------- Singleton
class RoutingConfigSingletonTests(SimpleTestCase):
    def setUp(self):
        RoutingConfig._reset_for_tests()

    def tearDown(self):
        RoutingConfig._reset_for_tests()

    def test_same_instance_every_time(self):
        self.assertIs(RoutingConfig(), RoutingConfig())
        self.assertIs(RoutingConfig(), RoutingConfig.instance())

    def test_defaults_from_proposal(self):
        cfg = RoutingConfig()
        self.assertEqual(cfg.max_ramp_slope_percent, 8.33)
        self.assertEqual(cfg.min_clear_width_mm, 900)

    def test_thread_safe_creation(self):
        results = []
        threads = [threading.Thread(target=lambda: results.append(RoutingConfig())) for _ in range(20)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(len({id(r) for r in results}), 1)

    @override_settings(ACCESSPATH_ROUTING={"MAX_RAMP_SLOPE_PERCENT": 5, "MIN_CLEAR_WIDTH_MM": 1000})
    def test_reload_reads_new_settings_into_same_instance(self):
        cfg = RoutingConfig()
        cfg.reload()
        self.assertEqual(cfg.max_ramp_slope_percent, 5.0)
        self.assertIs(cfg, RoutingConfig())


# --------------------------------------------------------------------------- Factory
class FactoryTests(SimpleTestCase):
    def test_strategy_factory_by_mode(self):
        self.assertIsInstance(RoutingStrategyFactory.create("shortest"), ShortestRouteStrategy)
        self.assertIsInstance(RoutingStrategyFactory.create("step_free"), StepFreeRouteStrategy)
        self.assertIsInstance(RoutingStrategyFactory.create("verified_wheelchair"), VerifiedWheelchairRouteStrategy)

    def test_strategy_factory_unknown_mode(self):
        with self.assertRaises(UnknownRoutingModeError):
            RoutingStrategyFactory.create("teleport")

    def test_strategy_factory_from_request_needs(self):
        req = SimpleNamespace(avoid_stairs=False, requires_wheelchair_access=False)
        self.assertIsInstance(RoutingStrategyFactory.for_request(req), ShortestRouteStrategy)
        req.avoid_stairs = True
        self.assertIsInstance(RoutingStrategyFactory.for_request(req), StepFreeRouteStrategy)
        req.requires_wheelchair_access = True
        self.assertIsInstance(RoutingStrategyFactory.for_request(req), VerifiedWheelchairRouteStrategy)

    def test_filter_factory_injects_config_values(self):
        f = PathFilterFactory.create("ramp_slope", RoutingConfig())
        self.assertIsInstance(f, RampSlopeFilter)
        self.assertEqual(f.max_slope_percent, RoutingConfig().max_ramp_slope_percent)
        w = PathFilterFactory.create("clear_width")
        self.assertIsInstance(w, ClearWidthFilter)
        a = PathFilterFactory.create("availability", blocked_path_ids={3, 4})
        self.assertIsInstance(a, AvailabilityFilter)
        self.assertEqual(a.blocked_path_ids, {3, 4})

    def test_filter_factory_unknown(self):
        with self.assertRaises(UnknownFilterError):
            PathFilterFactory.create("no_such_filter")

    def test_strategies_get_filters_from_factory(self):
        self.assertEqual(ShortestRouteStrategy().required_filters(RoutingConfig()), [])
        self.assertEqual([type(f) for f in StepFreeRouteStrategy().required_filters(RoutingConfig())], [StairFilter])
        keys = [f.key for f in VerifiedWheelchairRouteStrategy().required_filters(RoutingConfig())]
        self.assertEqual(keys, ["stairs", "verified", "clear_width"])


# --------------------------------------------------------------------------- Filters
class FilterRuleTests(SimpleTestCase):
    def test_missing_slope_excludes_ramp(self):
        f = RampSlopeFilter(8.33)
        self.assertFalse(f.allows(fake_path(1, 1, 2, "ramp", slope=None)))
        self.assertFalse(f.allows(fake_path(1, 1, 2, "ramp", slope=10)))
        self.assertTrue(f.allows(fake_path(1, 1, 2, "ramp", slope=6)))
        self.assertTrue(f.allows(fake_path(1, 1, 2, "corridor")))  # non-ramps unaffected

    def test_missing_width_excludes_path(self):
        f = ClearWidthFilter(900)
        self.assertFalse(f.allows(fake_path(1, 1, 2, width=None)))
        self.assertFalse(f.allows(fake_path(1, 1, 2, width=800)))
        self.assertTrue(f.allows(fake_path(1, 1, 2, width=900)))


# --------------------------------------------------------------------------- Builder
class GraphBuilderTests(SimpleTestCase):
    def setUp(self):
        self.paths = [
            fake_path(1, 10, 20, dist=5),
            fake_path(2, 20, 30, "stairs", dist=3),
            fake_path(3, 20, 40, dist=7, bidir=False),
        ]

    def test_fluent_build_and_reverse_edges(self):
        g = GraphBuilder().from_paths(self.paths).build()
        self.assertEqual([e.to_node_id for e in g.neighbours(10)], [20])
        reverse = [e for e in g.neighbours(20) if e.to_node_id == 10][0]
        self.assertTrue(reverse.reversed)
        # one-way path 3 has no reverse edge
        self.assertFalse(any(e.to_node_id == 20 for e in g.neighbours(40)))

    def test_filters_record_why_a_path_was_excluded(self):
        g = (GraphBuilder().from_paths(self.paths)
             .with_filter(StairFilter())
             .with_filter(AvailabilityFilter({3}))
             .build())
        self.assertEqual(g.excluded, {2: "stairs", 3: "availability"})
        self.assertEqual(g.edge_count, 2)  # only path 1, both directions

    def test_cost_function_is_applied(self):
        g = GraphBuilder().from_paths(self.paths[:1]).with_cost_function(lambda p: p.distance_m * 2).build()
        self.assertEqual(g.neighbours(10)[0].cost, 10)

    def test_diagram_style_build_signature(self):
        g = GraphBuilder().from_paths(self.paths).build([StairFilter()], lambda p: 1.0)
        self.assertIn(2, g.excluded)

    def test_builder_resets_after_build(self):
        b = GraphBuilder().from_paths(self.paths).with_filter(StairFilter())
        b.build()
        g2 = b.from_paths(self.paths).build()
        self.assertEqual(g2.excluded, {})


# --------------------------------------------------------------------------- Pilot data (DB)
class PilotDataTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def node(self, name):
        return Node.objects.get(name=name).id

    def build(self, mode, extra_keys=()):
        cfg = RoutingConfig()
        strategy = RoutingStrategyFactory.create(mode)
        filters = strategy.required_filters(cfg) + PathFilterFactory.create_many(extra_keys, cfg)
        filters.append(PathFilterFactory.create("availability", blocked_path_ids=ObstacleService().blocked_path_ids()))
        return GraphBuilder().with_filters(filters).with_cost_function(strategy.edge_cost).build()

    def test_lift_b_obstacle_blocks_its_lift_path(self):
        lift_b = Lift.objects.get(name="SAC Lift B")
        self.assertEqual(ObstacleService().blocked_path_ids(), set(lift_b.paths.values_list("id", flat=True)))

    def test_step_free_reaches_sac_third_floor_via_lift_a(self):
        g = self.build("step_free")
        self.assertTrue(reachable(g, self.node("Central Plaza"), self.node("SAC 310")))

    def test_step_free_with_avoid_steep_ramps_cannot_reach_nac(self):
        # steps -> excluded, steep ramp -> excluded, side ramp has unknown slope -> excluded
        g = self.build("step_free", extra_keys=["ramp_slope"])
        self.assertFalse(reachable(g, self.node("Central Plaza"), self.node("NAC 210")))
        g2 = self.build("step_free")
        self.assertTrue(reachable(g2, self.node("Central Plaza"), self.node("NAC 210")))

    def test_verified_wheelchair_cannot_use_unsurveyed_nac(self):
        g = self.build("verified_wheelchair")
        self.assertFalse(reachable(g, self.node("Central Plaza"), self.node("NAC 110")))
        self.assertTrue(reachable(g, self.node("Central Plaza"), self.node("SAC 205")))


class ObstacleRuleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def test_estimated_end_time_does_not_reopen(self):
        o = Obstacle.objects.get()
        o.end_time = timezone.now() - timedelta(hours=1)
        o.end_time_kind = Obstacle.EndTimeKind.ESTIMATED
        o.save()
        self.assertTrue(o.is_effective())
        self.assertTrue(ObstacleService().blocked_path_ids())

    def test_confirmed_end_time_reopens(self):
        o = Obstacle.objects.get()
        o.end_time = timezone.now() - timedelta(hours=1)
        o.end_time_kind = Obstacle.EndTimeKind.CONFIRMED
        o.save()
        self.assertFalse(o.is_effective())
        self.assertEqual(ObstacleService().blocked_path_ids(), set())

    def test_future_obstacle_not_yet_effective(self):
        o = Obstacle.objects.get()
        o.start_time = timezone.now() + timedelta(days=1)
        o.save()
        self.assertFalse(o.is_effective())

    def test_db_rejects_obstacle_with_two_targets(self):
        o = Obstacle.objects.get()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Obstacle.objects.create(lift=o.lift, path=Path.objects.first(),
                                    obstacle_type="other", created_by=o.created_by)

    def test_db_rejects_lift_path_without_lift(self):
        p = Path.objects.filter(path_type="corridor").first()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Path.objects.create(from_node=p.from_node, to_node=p.to_node, path_type="lift", distance_m=3)
