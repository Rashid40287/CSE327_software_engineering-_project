"""
DESIGN PATTERN 3 — BUILDER   [PATTERN: Builder] definition
==========================

Building the routable CampusGraph takes several optional steps:
  1. choose which paths to load (all paths, or a test list)
  2. add path filters (strategy filters + ramp filter + availability filter)
  3. choose the edge cost function (from the routing strategy)
  4. add reverse edges for bidirectional paths
  5. build -> CampusGraph (+ a record of which paths were excluded and why)

GraphBuilder lets RouteService assemble this step by step with a fluent
interface instead of one constructor with many parameters:

    graph = (GraphBuilder()
             .from_paths(Path.objects.all())
             .with_filters(filters)
             .with_cost_function(strategy.edge_cost)
             .build())

The diagram's shortcut GraphBuilder().build(filters, cost_fn) also works.
"""

from dataclasses import dataclass, field
from .strategies import path_cost


@dataclass(frozen=True)
class Edge:
    """One traversable direction of a Path."""

    to_node_id: int
    path: object          # campus.models.Path (or any object with the same fields)
    cost: float
    reversed: bool = False  # True when walking a bidirectional path to_node -> from_node


@dataclass
class CampusGraph:
    adjacency: dict = field(default_factory=dict)   # node_id -> list[Edge]
    excluded: dict = field(default_factory=dict)    # path_id -> filter key that rejected it

    def neighbours(self, node_id: int) -> list:
        return self.adjacency.get(node_id, [])

    def has_node(self, node_id: int) -> bool:
        return node_id in self.adjacency

    @property
    def edge_count(self) -> int:
        return sum(len(edges) for edges in self.adjacency.values())


class GraphBuilder:
    def __init__(self):
        self.reset()

    def reset(self) -> "GraphBuilder":
        self._paths = None
        self._filters = []
        self._cost_fn = path_cost
        self._include_reverse = True
        return self

    # ---- fluent building steps -------------------------------------------
    def from_paths(self, paths) -> "GraphBuilder":
        """Iterable of Path objects. Defaults to all Path rows from the DB."""
        self._paths = paths
        return self

    def with_filter(self, path_filter) -> "GraphBuilder":
        self._filters.append(path_filter)
        return self

    def with_filters(self, filters) -> "GraphBuilder":
        self._filters.extend(filters)
        return self

    def with_cost_function(self, cost_fn) -> "GraphBuilder":
        self._cost_fn = cost_fn
        return self

    def one_way_only(self) -> "GraphBuilder":
        """Ignore is_bidirectional (useful for tests/diagnostics)."""
        self._include_reverse = False
        return self

    # ---- final product -----------------------------------------------------
    def build(self, filters=None, cost_fn=None) -> CampusGraph:
        if filters is not None:
            self.with_filters(filters)
        if cost_fn is not None:
            self.with_cost_function(cost_fn)

        paths = self._paths if self._paths is not None else self._load_all_paths()
        graph = CampusGraph()

        for path in paths:
            rejected_by = self._first_rejecting_filter(path)
            if rejected_by is not None:
                graph.excluded[path.id] = rejected_by
                continue
            cost = self._cost_fn(path)
            graph.adjacency.setdefault(path.from_node_id, []).append(
                Edge(path.to_node_id, path, cost, reversed=False)
            )
            graph.adjacency.setdefault(path.to_node_id, [])
            if self._include_reverse and path.is_bidirectional:
                graph.adjacency[path.to_node_id].append(
                    Edge(path.from_node_id, path, cost, reversed=True)
                )

        self.reset()  # builder can be reused for the next request
        return graph

    # ---- helpers ------------------------------------------------------------
    def _first_rejecting_filter(self, path):
        for f in self._filters:
            if not f.allows(path):
                return f.key or type(f).__name__
        return None

    @staticmethod
    def _load_all_paths():
        from campus.models import Path
        return Path.objects.all()  # Graph building only requires path columns; hydrate selected route later.
