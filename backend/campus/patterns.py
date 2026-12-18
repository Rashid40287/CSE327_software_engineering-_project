"""
The design-pattern catalogue printed by  python manage.py show_patterns
(for the viva; it is not part of the app's user interface). Each entry says
WHAT the pattern does here, WHERE the code is, WHEN (in which use case) it runs,
and a LIVE check computed from the real code, proving the pattern is used.

In VS Code, search the project for  [PATTERN:  to jump to every place a
pattern is defined or used.
"""

from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied

from routing.adapters import MobilityProfileAdapter
from routing.config import RoutingConfig
from routing.factories import RoutingStrategyFactory
from routing.finders import DijkstraPathFinder, LoggingPathFinder, TimingPathFinder, describe_chain
from routing.graph import GraphBuilder

from .services.facade import AccessPathFacade
from .services.proxy import ObstacleServiceProxy


def _live_singleton():
    a, b = RoutingConfig(), RoutingConfig.instance()
    return (f"RoutingConfig() is RoutingConfig.instance() → {a is b} (both id {id(a)}). "
            f"Values: ramps ≤ {a.max_ramp_slope_percent:g}%, width ≥ {a.min_clear_width_mm} mm.")


def _live_factory():
    made = {m: type(RoutingStrategyFactory.create(m)).__name__ for m in RoutingStrategyFactory.available_modes()}
    return "Modes it can make now: " + "; ".join(f"'{k}' → {v}" for k, v in made.items()) + "."


def _live_builder():
    g = GraphBuilder().build()
    return f"GraphBuilder().build() on the current map → {len(g.adjacency)} places, {g.edge_count} walkable directions."


def _live_decorator():
    finder = LoggingPathFinder(TimingPathFinder(DijkstraPathFinder()))
    return f"Finder used for every route: {describe_chain(finder)}."


def _live_adapter():
    r = MobilityProfileAdapter(None).to_route_request(1, 2, {"requires_wheelchair_access": True})
    return (f"Guest + 'wheelchair' ticked → RouteRequest(avoid_stairs={r.avoid_stairs}, "
            f"avoid_steep_ramps={r.avoid_steep_ramps}, requires_wheelchair_access={r.requires_wheelchair_access}).")


def _live_facade():
    methods = [m for m in vars(AccessPathFacade) if not m.startswith("_")]
    return f"{len(methods)} public methods: " + ", ".join(methods) + "."


def _live_proxy():
    try:
        ObstacleServiceProxy(AnonymousUser()).create_obstacle(None, {})
        return "Not blocked (unexpected)."
    except PermissionDenied as e:
        return f"A guest tried create_obstacle() → blocked by the proxy: \"{e}\""


CATALOGUE = [
    {
        "number": 1, "name": "Singleton", "kind": "Creational",
        "class_name": "RoutingConfig", "file": "backend/routing/config.py",
        "what": "Keeps one shared copy of the accessibility limits: maximum ramp slope 8.33% and minimum "
                "clear width 900 mm.",
        "why": "Filters, strategies and RouteService must all use the same numbers. One instance means a "
               "change is seen everywhere and they can never disagree.",
        "when": "Every route calculation (UC-04), when the filters are made.",
        "used_by": ["routing/service.py: RouteService.__init__ and build_filters",
                    "routing/factories.py: PathFilterFactory.create"],
        "live": _live_singleton,
    },
    {
        "number": 2, "name": "Factory", "kind": "Creational",
        "class_name": "RoutingStrategyFactory, PathFilterFactory", "file": "backend/routing/factories.py",
        "what": "Creates the right routing strategy (shortest, step-free or verified wheelchair) from the "
                "user's needs, and creates each path filter with its settings filled in.",
        "why": "RouteService only knows the interfaces. Adding a new routing mode means registering one "
               "class; RouteService does not change.",
        "when": "Every route calculation (UC-03 Set Accessibility Needs, UC-04).",
        "used_by": ["routing/service.py: select_strategy, build_filters",
                    "routing/strategies.py: required_filters"],
        "live": _live_factory,
    },
    {
        "number": 3, "name": "Builder", "kind": "Creational",
        "class_name": "GraphBuilder → CampusGraph", "file": "backend/routing/graph.py",
        "what": "Builds the walkable graph step by step: which paths, which filters, which cost, and "
                "reverse directions for two-way paths. It also records why each path was left out.",
        "why": "The graph has several optional parts; a fluent builder is clearer than one constructor "
               "with many parameters.",
        "when": "Every route calculation (UC-04), after the filters are ready.",
        "used_by": ["routing/service.py: calculate_route"],
        "live": _live_builder,
    },
    {
        "number": 4, "name": "Decorator", "kind": "Structural",
        "class_name": "TimingPathFinder, LoggingPathFinder", "file": "backend/routing/finders.py",
        "what": "Wraps the Dijkstra path finder to time each search and log it, without changing "
                "Dijkstra's code.",
        "why": "Timing proves the performance requirement (95% of routes under 2 s); logging helps "
               "debugging. Both can be added or removed independently.",
        "when": "Every route search (UC-04) and the perf_test command.",
        "used_by": ["campus/services/facade.py: _route_service"],
        "live": _live_decorator,
    },
    {
        "number": 5, "name": "Adapter", "kind": "Structural",
        "class_name": "MobilityProfileAdapter, RouteResultAdapter", "file": "backend/routing/adapters.py",
        "what": "Converts a saved mobility profile into a route request, and converts the route result "
                "into the JSON the React map uses.",
        "why": "The database, the routing engine and the front end each use their own format; adapters "
               "connect them without changing any of them.",
        "when": "Every route request (UC-04, UC-10 Manage Mobility Profile, UC-13 Open Saved Route).",
        "used_by": ["campus/services/facade.py: plan_route"],
        "live": _live_adapter,
    },
    {
        "number": 6, "name": "Facade", "kind": "Structural",
        "class_name": "AccessPathFacade", "file": "backend/campus/services/facade.py",
        "what": "One simple entry point for every feature: plan a route, open a saved route, report, "
                "verify, reject, create and resolve obstacles.",
        "why": "The REST API and the Admin Panel both call the same facade, so neither can skip an "
               "obstacle rule or a permission check.",
        "when": "Every API request and every admin action (UC-01 to UC-22).",
        "used_by": ["campus/api.py and accounts/api.py: every view",
                    "campus/admin_api.py: the in-app admin dashboard",
                    "campus/admin.py, accounts/admin.py: Django admin save and actions"],
        "live": _live_facade,
    },
    {
        "number": 7, "name": "Proxy", "kind": "Structural",
        "class_name": "ObstacleServiceProxy", "file": "backend/campus/services/proxy.py",
        "what": "Stands in front of ObstacleService. Reading closures is open to everyone; creating, "
                "verifying or resolving obstacles is allowed for administrators only.",
        "why": "Security requirement: only admins may change obstacle data. Because the facade only "
               "hands out the proxy, a new feature cannot forget the check.",
        "when": "Routing reads closures through it (UC-04, UC-06); admin work goes through its checks "
                "(UC-19 to UC-22).",
        "used_by": ["campus/services/facade.py: _obstacles", "campus/api.py: resolve_obstacle (POST /api/obstacles/<id>/resolve/)",
                    "campus/admin_api.py: every admin dashboard change (through the facade)"],
        "live": _live_proxy,
    },
]


def catalogue():
    out = []
    for entry in CATALOGUE:
        e = {k: v for k, v in entry.items() if k != "live"}
        try:
            e["live"] = entry["live"]()
        except Exception as exc:  # noqa: BLE001 – the page should still load
            e["live"] = f"Live check failed: {exc}"
        out.append(e)
    return out
