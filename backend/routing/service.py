"""
RouteService (Figure 8, sequence diagram Figure 10).

calculate_route(request):
  1. select a strategy           -> RoutingStrategyFactory   (Factory)
  2. build the filter list       -> PathFilterFactory        (Factory) + RoutingConfig (Singleton)
  3. build the filtered graph    -> GraphBuilder             (Builder)
  4. search it                   -> decorated DijkstraPathFinder (Decorator)
  5. return a RouteResult split into per-floor RouteSegments with text directions,
     or a no-route result with the current closures.
"""

from dataclasses import dataclass, field, replace

from django.utils import timezone

from .config import RoutingConfig
from .factories import PathFilterFactory, RoutingStrategyFactory
from .finders import DijkstraPathFinder, TimingPathFinder
from .graph import GraphBuilder


class RouteRequestError(ValueError):
    pass


@dataclass
class RouteRequest:
    start_node_id: int
    end_node_id: int
    avoid_stairs: bool = False
    avoid_steep_ramps: bool = False
    requires_wheelchair_access: bool = False

    @classmethod
    def from_profile(cls, profile, start_node_id, end_node_id, overrides=None):
        """Diagram method; the conversion itself lives in MobilityProfileAdapter."""
        from .adapters import MobilityProfileAdapter
        return MobilityProfileAdapter(profile).to_route_request(start_node_id, end_node_id, overrides)


@dataclass
class RouteStep:
    """One path walked in a given direction."""
    path: object
    from_node: object
    to_node: object
    reversed: bool
    instruction: str
    extra_paths: list = field(default_factory=list)  # further paths merged into this step (lift ride, corridor run)
    distance_m: float | None = None
    nodes: list = field(default_factory=list)  # every node walked through, in order (for drawing the line)


@dataclass
class RouteSegment:
    map_layer: object
    steps: list = field(default_factory=list)
    entry_node: object = None

    @property
    def paths(self):
        return [p for s in self.steps if s.path is not None for p in [s.path, *s.extra_paths]]

    @property
    def directions(self):
        return [s.instruction for s in self.steps]


@dataclass
class RouteResult:
    found: bool
    request: RouteRequest
    strategy_mode: str
    total_distance_m: float | None = None
    routing_cost: float | None = None
    cost_unit: str = "metres"
    start_node: object = None
    end_node: object = None
    segments: list = field(default_factory=list)
    effective_obstacles: list = field(default_factory=list)
    message: str = ""
    search_ms: float | None = None
    trace: list = field(default_factory=list)  # which design pattern did what (shown in the app)


class DirectionWriter:
    """Turns one traversed path into a plain-language instruction."""

    @staticmethod
    def layer_label(layer):
        return layer.name

    def instruction(self, path, from_node, to_node):
        distance = float(path.distance_m) if path.distance_m is not None else None
        suffix = f" ({distance:g} m)" if distance is not None else ""
        t = path.path_type
        changes_layer = from_node.map_layer_id != to_node.map_layer_id
        if t == "lift":
            name = path.lift.name if path.lift else "the lift"
            return f"Take {name} to {self.layer_label(to_node.map_layer)}."
        if t == "stairs":
            if changes_layer:
                return f"Take the stairs to {self.layer_label(to_node.map_layer)}."
            return f"Use the steps to {to_node.name}{suffix}."
        if t == "ramp":
            slope = f", {float(path.slope_percent):g}% slope" if path.slope_percent is not None else ""
            return f"Take the ramp to {to_node.name}{suffix}{slope}."
        if t == "door":
            if changes_layer:
                return f"Go through {to_node.name} into {self.layer_label(to_node.map_layer)}."
            if to_node.node_type in ("junction", "door_threshold"):
                return "Go through the door into the corridor."
            return f"Go through the door to {to_node.name}."
        if t == "outdoor":
            return self.outdoor(to_node, distance)
        return self.corridor(to_node, distance)

    def outdoor(self, to_node, distance_m):
        suffix = f" ({distance_m:g} m)" if distance_m is not None else ""
        return f"Walk outside to {to_node.name}{suffix}."

    def corridor(self, to_node, distance_m):
        suffix = f" ({distance_m:g} m)" if distance_m is not None else ""
        if to_node.node_type == "junction":
            return f"Follow the corridor for {distance_m:g} m." if distance_m is not None else "Follow the marked corridor."
        if to_node.node_type == "door_threshold":
            return f"Follow the corridor to {to_node.name}{suffix}."
        return f"Follow the corridor to {to_node.name}{suffix}."


class RouteService:
    def __init__(self, config=None, obstacle_service=None, graph_builder=None, finder=None,
                 direction_writer=None):
        from campus.services.obstacle_service import ObstacleService
        self.config = config or RoutingConfig()  # [PATTERN: Singleton] always the same shared object
        self.obstacle_service = obstacle_service or ObstacleService()
        self.graph_builder = graph_builder or GraphBuilder()
        self.finder = finder or TimingPathFinder(DijkstraPathFinder())  # [PATTERN: Decorator]
        self.direction_writer = direction_writer or DirectionWriter()

    # -- steps from the class diagram -------------------------------------------
    def select_strategy(self, request: RouteRequest):
        return RoutingStrategyFactory.for_request(request)

    def build_filters(self, strategy, request: RouteRequest, at=None):
        filters = list(strategy.required_filters(self.config))
        if request.avoid_steep_ramps:
            filters.append(PathFilterFactory.create("ramp_slope", self.config))
        filters.append(PathFilterFactory.create(
            "availability", blocked_path_ids=self.obstacle_service.blocked_path_ids(at)))
        return filters

    def calculate_route(self, request: RouteRequest, at=None) -> RouteResult:
        from campus.models import Node, Path
        from .finders import describe_chain
        at = at or timezone.now()
        nodes = Node.objects.select_related("map_layer__building").in_bulk(
            [request.start_node_id, request.end_node_id])
        if request.start_node_id not in nodes or request.end_node_id not in nodes:
            raise RouteRequestError("Start or destination does not exist.")
        trace = []

        # [PATTERN: Factory] the factory picks the concrete strategy from the user's needs
        strategy = self.select_strategy(request)
        trace.append(_t("Factory", "RoutingStrategyFactory.for_request()",
                        f"Chose {type(strategy).__name__} for these needs."))

        # [PATTERN: Factory + Singleton] filters are made by the factory with values from the one RoutingConfig
        filters = self.build_filters(strategy, request, at)
        trace.append(_t("Singleton", "RoutingConfig()",
                        f"Read the shared settings object (id {id(self.config)}): ramps up to "
                        f"{self.config.max_ramp_slope_percent:g}% slope, paths at least "
                        f"{self.config.min_clear_width_mm} mm wide."))
        trace.append(_t("Factory", "PathFilterFactory.create()",
                        "Made filters: " + ", ".join(type(f).__name__ for f in filters) + "."))
        trace.append(_t("Proxy", f"{type(self.obstacle_service).__name__}.blocked_path_ids()",
                        f"Read {len(filters[-1].blocked_path_ids)} closed path(s). Reading is open to everyone; "
                        f"changing obstacles is checked."))

        # [PATTERN: Builder] the filtered graph is assembled step by step
        # v7 layers form one unified dataset. Don't load unrelated legacy/test data
        # into a campus request; both endpoints must belong to the same map version.
        version = nodes[request.start_node_id].map_layer.map_version
        other_version = nodes[request.end_node_id].map_layer.map_version
        paths = Path.objects.filter(from_node__map_layer__map_version=version,
                                    to_node__map_layer__map_version=version) if version == other_version else Path.objects.none()
        graph = (self.graph_builder
                 .from_paths(paths)
                 .with_filters(filters)
                 .with_cost_function(strategy.edge_cost)
                 .build())
        reasons = {}
        for why in graph.excluded.values():
            reasons[why] = reasons.get(why, 0) + 1
        left_out = ", ".join(f"{v} by {k}" for k, v in sorted(reasons.items())) or "none"
        trace.append(_t("Builder", "GraphBuilder().with_filters().with_cost_function().build()",
                        f"Built a graph with {graph.edge_count} usable directions; paths left out: {left_out}."))

        # [PATTERN: Decorator] the finder may be wrapped by timing/logging decorators
        edges = self.finder.find(graph, request.start_node_id, request.end_node_id)
        search_ms = getattr(self.finder, "last_duration_ms", None)
        timing = f" took {search_ms:.2f} ms" if search_ms is not None else " ran"
        trace.append(_t("Decorator", describe_chain(self.finder),
                        f"Dijkstra search{timing}; the decorators added timing and logging around it."))

        if edges is None:
            return RouteResult(
                found=False, request=request, strategy_mode=strategy.mode,
                start_node=nodes[request.start_node_id], end_node=nodes[request.end_node_id],
                effective_obstacles=list(self.obstacle_service.effective_obstacles(at)),
                message="No route meets the needs you selected. These closures are in force now.",
                search_ms=search_ms, trace=trace,
            )

        # Hydrate related rows for the selected route only, not hundreds of unused paths.
        selected = Path.objects.select_related("from_node__map_layer__building", "to_node__map_layer__building", "lift").in_bulk(
            [e.path.id for e in edges])
        edges = [replace(e, path=selected[e.path.id]) for e in edges]
        segments = self._split_into_segments(nodes[request.start_node_id], edges)
        known_distance = all(e.path.distance_m is not None for e in edges)
        total = round(sum(float(e.path.distance_m) for e in edges), 2) if known_distance else None
        cost = round(sum(e.cost for e in edges), 4)
        cost_unit = "map_units" if any(e.path.routing_cost is not None for e in edges) else "metres"
        return RouteResult(found=True, request=request, strategy_mode=strategy.mode,
                           start_node=nodes[request.start_node_id], end_node=nodes[request.end_node_id],
                           total_distance_m=total, routing_cost=cost, cost_unit=cost_unit, segments=segments, search_ms=search_ms,
                           trace=trace)

    # -- helpers -----------------------------------------------------------------
    def _split_into_segments(self, start_node, edges):
        """Keep journey order; start a new segment whenever the route moves to another layer
        (so repeated visits to the same floor become separate segments)."""
        segments = [RouteSegment(map_layer=start_node.map_layer, entry_node=start_node)]
        for edge in edges:
            p = edge.path
            a, b = (p.to_node, p.from_node) if edge.reversed else (p.from_node, p.to_node)
            if self._continues_ride(segments, p):
                # e.g. Lift A 1->2 then 2->3: one step "Take Lift A to Floor 3", no empty Floor 2 segment
                segments.pop()
                prev = segments[-1].steps[-1]
                prev.extra_paths.append(p)
                prev.to_node = b
                prev.nodes.append(b)
                prev.distance_m = round(prev.distance_m + float(p.distance_m), 2) if prev.distance_m is not None and p.distance_m is not None else None
                prev.instruction = self.direction_writer.instruction(p, prev.from_node, b)
                segments.append(RouteSegment(map_layer=b.map_layer, entry_node=b))
                continue
            steps = segments[-1].steps
            if p.path_type in ("corridor", "outdoor") and steps and steps[-1].path is not None \
                    and steps[-1].path.path_type == p.path_type:
                # several corridor (or outdoor) pieces in a row read as one instruction
                prev = steps[-1]
                prev.extra_paths.append(p)
                prev.to_node = b
                prev.nodes.append(b)
                prev.distance_m = round(prev.distance_m + float(p.distance_m), 2) if prev.distance_m is not None and p.distance_m is not None else None
                writer = self.direction_writer.corridor if p.path_type == "corridor" else self.direction_writer.outdoor
                prev.instruction = writer(b, prev.distance_m)
            else:
                steps.append(RouteStep(
                    path=p, from_node=a, to_node=b, reversed=edge.reversed,
                    instruction=self.direction_writer.instruction(p, a, b), distance_m=float(p.distance_m) if p.distance_m is not None else None,
                    nodes=[a, b]))
            if b.map_layer_id != segments[-1].map_layer.id:
                segments.append(RouteSegment(map_layer=b.map_layer, entry_node=b))
        segments[-1].steps.append(RouteStep(None, None, None, False, "You have arrived."))
        return segments

    @staticmethod
    def _continues_ride(segments, path):
        """True if `path` continues the same lift (or stair flight) the previous step used."""
        if len(segments) < 2 or segments[-1].steps or path.path_type not in ("lift", "stairs"):
            return False
        prev_step = segments[-2].steps[-1]
        prev = prev_step.path
        if prev is None or prev.path_type != path.path_type:
            return False
        return path.path_type == "stairs" or prev.lift_id == path.lift_id


def _t(pattern, where, what):
    return {"pattern": pattern, "where": where, "what": what}
