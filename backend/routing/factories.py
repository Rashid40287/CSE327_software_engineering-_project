"""
DESIGN PATTERN 2 — FACTORY   [PATTERN: Factory] definition
==========================

Two factories hide *which concrete class* gets created:

1. RoutingStrategyFactory
   RouteService only knows the RoutingStrategy interface. The factory looks at
   the request (or a mode name) and returns ShortestRouteStrategy,
   StepFreeRouteStrategy or VerifiedWheelchairRouteStrategy.
   Adding a new mode = register one class; RouteService does not change
   (Open/Closed principle).

2. PathFilterFactory
   Filters need values from RoutingConfig (slope limit, width limit) or from
   the obstacle data. The factory creates each filter by key and injects those
   values, so callers never deal with constructor details.
"""

from .config import RoutingConfig
from .filters import (
    AvailabilityFilter,
    ClearWidthFilter,
    PathFilter,
    RampSlopeFilter,
    StairFilter,
    VerificationFilter,
)
from .strategies import (
    RoutingStrategy,
    ShortestRouteStrategy,
    StepFreeRouteStrategy,
    VerifiedWheelchairRouteStrategy,
)


class UnknownRoutingModeError(ValueError):
    pass


class UnknownFilterError(ValueError):
    pass


class RoutingStrategyFactory:
    _registry: dict[str, type[RoutingStrategy]] = {
        ShortestRouteStrategy.mode: ShortestRouteStrategy,
        StepFreeRouteStrategy.mode: StepFreeRouteStrategy,
        VerifiedWheelchairRouteStrategy.mode: VerifiedWheelchairRouteStrategy,
    }

    @classmethod
    def register(cls, strategy_cls: type[RoutingStrategy]):
        """Plug in a new routing mode without touching existing code."""
        cls._registry[strategy_cls.mode] = strategy_cls
        return strategy_cls

    @classmethod
    def create(cls, mode: str) -> RoutingStrategy:
        try:
            return cls._registry[mode]()
        except KeyError:
            raise UnknownRoutingModeError(
                f"Unknown routing mode '{mode}'. Available: {sorted(cls._registry)}"
            ) from None

    @classmethod
    def for_request(cls, request) -> RoutingStrategy:
        """Pick the strategy from the user's needs (RouteService.select_strategy)."""
        if getattr(request, "requires_wheelchair_access", False):
            return cls.create(VerifiedWheelchairRouteStrategy.mode)
        if getattr(request, "avoid_stairs", False):
            return cls.create(StepFreeRouteStrategy.mode)
        return cls.create(ShortestRouteStrategy.mode)

    @classmethod
    def available_modes(cls) -> list[str]:
        return sorted(cls._registry)


class PathFilterFactory:
    @staticmethod
    def create(key: str, config: RoutingConfig | None = None, **kwargs) -> PathFilter:
        config = config or RoutingConfig()
        if key == StairFilter.key:
            return StairFilter()
        if key == RampSlopeFilter.key:
            return RampSlopeFilter(max_slope_percent=config.max_ramp_slope_percent)
        if key == ClearWidthFilter.key:
            return ClearWidthFilter(min_clear_width_mm=config.min_clear_width_mm)
        if key == VerificationFilter.key:
            return VerificationFilter()
        if key == AvailabilityFilter.key:
            return AvailabilityFilter(blocked_path_ids=kwargs.get("blocked_path_ids", ()))
        raise UnknownFilterError(f"Unknown path filter '{key}'")

    @classmethod
    def create_many(cls, keys, config: RoutingConfig | None = None, **kwargs) -> list[PathFilter]:
        return [cls.create(k, config, **kwargs) for k in keys]
