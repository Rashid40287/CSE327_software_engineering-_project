"""
Path filters (Figure 7). Every accessibility or availability check is a small
class implementing PathFilter.allows(path). A path is used only if ALL filters
allow it.

Rule from the proposal: no assumptions — if the information needed to verify
a requirement is missing, the path is excluded.

Instances are created by PathFilterFactory (routing/factories.py), not directly.
"""

from abc import ABC, abstractmethod


class PathFilter(ABC):
    """«interface» PathFilter"""

    #: short key used by PathFilterFactory and in diagnostics
    key: str = ""

    @abstractmethod
    def allows(self, path) -> bool:
        ...

    def __repr__(self):
        return f"{type(self).__name__}()"


class StairFilter(PathFilter):
    """Step-free routing: never use stairs."""

    key = "stairs"

    def allows(self, path) -> bool:
        return path.path_type != "stairs" and getattr(path, "step_free", True)


class RampSlopeFilter(PathFilter):
    """Avoid steep ramps. A ramp with unknown slope is excluded."""

    key = "ramp_slope"

    def __init__(self, max_slope_percent: float):
        self.max_slope_percent = max_slope_percent

    def allows(self, path) -> bool:
        if path.path_type != "ramp":
            return True
        if path.slope_percent is None:
            return False  # missing data -> exclude
        return float(path.slope_percent) <= self.max_slope_percent

    def __repr__(self):
        return f"RampSlopeFilter(max_slope_percent={self.max_slope_percent})"


class ClearWidthFilter(PathFilter):
    """Verified wheelchair mode: every path must be wide enough. Unknown width is excluded."""

    key = "clear_width"

    def __init__(self, min_clear_width_mm: int):
        self.min_clear_width_mm = min_clear_width_mm

    def allows(self, path) -> bool:
        if path.clear_width_mm is None:
            return False
        return path.clear_width_mm >= self.min_clear_width_mm

    def __repr__(self):
        return f"ClearWidthFilter(min_clear_width_mm={self.min_clear_width_mm})"


class VerificationFilter(PathFilter):
    """Verified wheelchair mode: only surveyed paths."""

    key = "verified"

    def allows(self, path) -> bool:
        return bool(path.accessibility_verified)


class AvailabilityFilter(PathFilter):
    """Excludes paths blocked by effective obstacles (on the path or its lift).
    Built from ObstacleService.blocked_path_ids(at)."""

    key = "availability"

    def __init__(self, blocked_path_ids):
        self.blocked_path_ids = frozenset(blocked_path_ids)

    def allows(self, path) -> bool:
        return path.id not in self.blocked_path_ids

    def __repr__(self):
        return f"AvailabilityFilter(blocked={sorted(self.blocked_path_ids)})"
