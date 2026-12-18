"""
Routing strategies (Figure 8, Strategy pattern from the proposal).

Each strategy says which filters it needs and how much an edge costs.
Strategies get their filters from PathFilterFactory so they never call
filter constructors themselves. Strategies are created by
RoutingStrategyFactory (routing/factories.py).
"""

from abc import ABC, abstractmethod


def path_cost(path):
    """Use source graph units when provided; legacy graphs use measured/estimated metres."""
    cost = getattr(path, "routing_cost", None)
    return float(cost if cost is not None else path.distance_m)


class RoutingStrategy(ABC):
    """«interface» RoutingStrategy"""

    mode: str = ""
    label: str = ""

    @abstractmethod
    def required_filters(self, config) -> list:
        """Filters that this mode always needs (hard constraints)."""

    def edge_cost(self, path) -> float:
        return path_cost(path)


class ShortestRouteStrategy(RoutingStrategy):
    """Standard mode: shortest distance; stairs allowed."""

    mode = "shortest"
    label = "Shortest route"

    def required_filters(self, config) -> list:
        return []


class StepFreeRouteStrategy(RoutingStrategy):
    """No stairs anywhere on the route, including between floors/buildings."""

    mode = "step_free"
    label = "Step-free route"

    def required_filters(self, config) -> list:
        from .factories import PathFilterFactory
        return [PathFilterFactory.create("stairs", config)]  # [PATTERN: Factory]


class VerifiedWheelchairRouteStrategy(RoutingStrategy):
    """«stretch» Step-free + only surveyed paths + minimum clear width."""

    mode = "verified_wheelchair"
    label = "Verified wheelchair route"

    def required_filters(self, config) -> list:
        from .factories import PathFilterFactory
        return PathFilterFactory.create_many(["stairs", "verified", "clear_width"], config)  # [PATTERN: Factory]
