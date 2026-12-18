"""
DESIGN PATTERN 6 — FACADE   [PATTERN: Facade] definition
=========================

Behind one AccessPath feature there are many classes: RouteService,
RoutingStrategyFactory, PathFilterFactory, GraphBuilder, decorated finders,
ObstacleService and its Proxy, MobilityProfileAdapter, RouteResultAdapter,
plus several models.

AccessPathFacade gives the REST API views and the Django Admin one small,
simple interface:

    facade.search_locations("SAC")
    facade.plan_route(user, start_id, end_id, overrides)
    facade.open_saved_route(user, saved_route)
    facade.current_closures()
    facade.submit_report(user, description, path_id=.., lift_id=..)
    facade.verify_report(admin, report, merge=True)
    facade.reject_report(admin, report)
    facade.create_obstacle(admin, target, data)
    facade.resolve_obstacle(admin, obstacle)

Because the API and the Admin Panel both call these same methods, the
obstacle rules and permission checks cannot be skipped by either one.
"""

from django.core.exceptions import ValidationError
from django.db.models import Q

from campus.models import Lift, Node, Path
from routing.adapters import MobilityProfileAdapter, ObstacleAdapter, RouteResultAdapter
from routing.finders import DijkstraPathFinder, LoggingPathFinder, TimingPathFinder
from routing.service import RouteService

from .proxy import ObstacleServiceProxy


class AccessPathFacade:
    # ----------------------------------------------------------- internals
    @staticmethod
    def _obstacles(user):
        # [PATTERN: Proxy] callers only ever get the protection proxy, never the real ObstacleService
        return ObstacleServiceProxy(user)

    def _route_service(self, user):
        return RouteService(
            obstacle_service=self._obstacles(user),
            # [PATTERN: Decorator] logging wraps timing, which wraps the real Dijkstra finder
            finder=LoggingPathFinder(TimingPathFinder(DijkstraPathFinder())),
        )

    @staticmethod
    def _profile(user):
        if user is None or not user.is_authenticated:
            return None
        return getattr(user, "mobility_profile", None)

    # ------------------------------------------------------------- routing
    def search_locations(self, query: str, limit: int = 20):
        qs = Node.objects.filter(is_searchable=True).select_related("map_layer__building")
        query = (query or "").strip()
        if query.upper() == "F3-NA-311":
            query = "F3-NAC-311"
        if query:
            qs = qs.filter(Q(name__icontains=query) | Q(external_id__icontains=query) | Q(wing__iexact=query) | Q(map_layer__building__code__iexact=query)
                           | Q(map_layer__building__name__icontains=query))
        if query.lower() == "male" or query.lower().startswith("male "):
            qs = qs.exclude(name__istartswith="Female ")
        return list(qs.order_by("name")[:limit])

    def plan_route(self, user, start_node_id, end_node_id, overrides=None, use_profile=True,
                   include_trace=False) -> dict:
        """include_trace=True adds a step-by-step list of which design pattern did what
        (used by `python manage.py show_patterns`; never sent to the app)."""
        # [PATTERN: Facade] one call from the API view hides the whole routing subsystem
        profile = self._profile(user) if use_profile else None
        # [PATTERN: Adapter] saved MobilityProfile (or guest) + one-off overrides -> RouteRequest
        request = MobilityProfileAdapter(profile).to_route_request(start_node_id, end_node_id, overrides)
        result = self._route_service(user).calculate_route(request)
        # [PATTERN: Adapter] RouteResult objects -> JSON shape the React map expects
        data = RouteResultAdapter.to_dict(result)
        if not include_trace:
            return data
        source = "your saved mobility profile" if profile else "a guest with no saved profile"
        data["trace"] = [
            {"pattern": "Facade", "where": "AccessPathFacade.plan_route()",
             "what": "The API view made one call; the facade ran every step below."},
            {"pattern": "Adapter", "where": "MobilityProfileAdapter.to_route_request()",
             "what": f"Turned {source} plus the boxes you ticked into a RouteRequest."},
            *result.trace,
            {"pattern": "Adapter", "where": "RouteResultAdapter.to_dict()",
             "what": f"Turned the result into JSON for the React app ({len(data['segments'])} map part(s))."},
        ]
        return data

    def open_saved_route(self, user, saved_route, overrides=None) -> dict:
        """Saved routes keep only start/end; the route is always recalculated now (UC-13 includes UC-04)."""
        return self.plan_route(user, saved_route.start_node_id, saved_route.end_node_id, overrides)

    def current_closures(self, user=None) -> list:
        return [ObstacleAdapter.to_dict(o) for o in self._obstacles(user).effective_obstacles()]

    # ------------------------------------------------------------- reports
    def submit_report(self, user, description, path_id=None, lift_id=None):
        from accounts.models import ObstacleReport
        if bool(path_id) == bool(lift_id):
            raise ValidationError("Choose exactly one path or one lift.")
        if not description or not description.strip():
            raise ValidationError("Please describe the obstacle.")
        path = Path.objects.get(pk=path_id) if path_id else None
        lift = Lift.objects.get(pk=lift_id) if lift_id else None
        # Saved as Pending: it has no effect on routing until an admin verifies it.
        return ObstacleReport.objects.create(reporter=user, path=path, lift=lift,
                                             description=description.strip())

    def verify_report(self, admin, report, merge=True):
        proxy = self._obstacles(admin)
        existing = proxy.effective_obstacle_on(report.target()) if merge else None
        return proxy.verify_report(report, existing=existing)

    def reject_report(self, admin, report):
        return self._obstacles(admin).reject_report(report)

    # ----------------------------------------------------------- obstacles
    def create_obstacle(self, admin, target, data):
        return self._obstacles(admin).create_obstacle(target, data)

    def update_obstacle(self, admin, obstacle):
        return self._obstacles(admin).update_obstacle(obstacle)

    def resolve_obstacle(self, admin, obstacle):
        return self._obstacles(admin).resolve_obstacle(obstacle)


facade = AccessPathFacade()
