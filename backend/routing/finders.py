"""
Path finders: DijkstraPathFinder (Figure 8) plus decorators.

DESIGN PATTERN 4 — DECORATOR   [PATTERN: Decorator] definition
============================

TimingPathFinder and LoggingPathFinder implement the same PathFinder
interface as DijkstraPathFinder and *wrap* another finder. They add
behaviour before/after find() without changing Dijkstra's code, and they
can be stacked in any order:

    finder = LoggingPathFinder(TimingPathFinder(DijkstraPathFinder()))

* TimingPathFinder measures each search, keeps the last duration and warns
  when a search exceeds the budget. This supports the performance requirement
  (95 % of route requests under 2 s).
* LoggingPathFinder writes which nodes were searched and whether a route was found.

RouteService only sees "a PathFinder", so it does not know (or care) whether
it got the plain finder or a decorated one.
"""

import heapq
import itertools
import logging
import time
from abc import ABC, abstractmethod

logger = logging.getLogger("accesspath.routing")


class PathFinder(ABC):
    @abstractmethod
    def find(self, graph, start_id: int, end_id: int):
        """Return the list of Edges from start to end, or None if unreachable."""


class DijkstraPathFinder(PathFinder):
    def find(self, graph, start_id, end_id):
        if start_id == end_id:
            return []
        if not graph.has_node(start_id) or not graph.has_node(end_id):
            return None

        tie = itertools.count()  # avoids comparing Edge objects when costs tie
        dist = {start_id: 0.0}
        came_from = {}            # node_id -> (previous_node_id, Edge)
        heap = [(0.0, next(tie), start_id)]
        done = set()

        while heap:
            d, _, node = heapq.heappop(heap)
            if node in done:
                continue
            if node == end_id:
                break
            done.add(node)
            for edge in graph.neighbours(node):
                nd = d + edge.cost
                if nd < dist.get(edge.to_node_id, float("inf")):
                    dist[edge.to_node_id] = nd
                    came_from[edge.to_node_id] = (node, edge)
                    heapq.heappush(heap, (nd, next(tie), edge.to_node_id))

        if end_id not in came_from:
            return None
        edges, cur = [], end_id
        while cur != start_id:
            prev, edge = came_from[cur]
            edges.append(edge)
            cur = prev
        edges.reverse()
        return edges


class PathFinderDecorator(PathFinder):
    """Base decorator: holds the wrapped finder and forwards by default."""

    def __init__(self, inner: PathFinder):
        self.inner = inner

    def find(self, graph, start_id, end_id):
        return self.inner.find(graph, start_id, end_id)

    def __getattr__(self, name):
        # Transparent wrapper: attributes like last_duration_ms of an inner
        # decorator stay reachable through any number of outer decorators.
        return getattr(self.inner, name)


class TimingPathFinder(PathFinderDecorator):
    def __init__(self, inner: PathFinder, budget_ms: float = 2000):
        super().__init__(inner)
        self.budget_ms = budget_ms
        self.last_duration_ms = None

    def find(self, graph, start_id, end_id):
        t0 = time.perf_counter()
        try:
            return self.inner.find(graph, start_id, end_id)
        finally:
            self.last_duration_ms = (time.perf_counter() - t0) * 1000
            if self.last_duration_ms > self.budget_ms:
                logger.warning("Route search %s->%s took %.0f ms (budget %.0f ms)",
                               start_id, end_id, self.last_duration_ms, self.budget_ms)


class LoggingPathFinder(PathFinderDecorator):
    def find(self, graph, start_id, end_id):
        logger.info("Searching route %s -> %s on graph with %d edges", start_id, end_id, graph.edge_count)
        result = self.inner.find(graph, start_id, end_id)
        logger.info("Route %s -> %s: %s", start_id, end_id,
                    "not found" if result is None else f"{len(result)} steps")
        return result


def describe_chain(finder) -> str:
    """'LoggingPathFinder(TimingPathFinder(DijkstraPathFinder()))' – shows how the decorators are stacked."""
    names, cur = [], finder
    while cur is not None:
        names.append(type(cur).__name__)
        cur = cur.__dict__.get("inner")
    return "(".join(names) + "()" + ")" * (len(names) - 1)
