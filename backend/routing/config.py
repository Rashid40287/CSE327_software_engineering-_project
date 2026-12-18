"""
DESIGN PATTERN 1 — SINGLETON   [PATTERN: Singleton] definition
============================

RoutingConfig (Figure 8) holds the routing thresholds:
    max_ramp_slope_percent = 8.33
    min_clear_width_mm     = 900

Why Singleton: every filter, strategy and the RouteService must read the
*same* thresholds. If each created its own config, an admin change in one
place could leave another part of the system using stale numbers. A single
shared instance guarantees one source of truth, and settings are read once.

Usage:
    config = RoutingConfig()          # always the same object
    config is RoutingConfig()         # True
    RoutingConfig.instance()          # explicit accessor, same object
"""

import threading

from django.conf import settings


class RoutingConfig:
    _instance = None
    _lock = threading.Lock()  # thread-safe: Django may serve requests in threads

    DEFAULT_MAX_RAMP_SLOPE_PERCENT = 8.33
    DEFAULT_MIN_CLEAR_WIDTH_MM = 900

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                # double-checked locking: another thread may have created it meanwhile
                if cls._instance is None:
                    instance = super().__new__(cls)
                    instance._load_from_settings()
                    cls._instance = instance
        return cls._instance

    @classmethod
    def instance(cls) -> "RoutingConfig":
        return cls()

    def _load_from_settings(self):
        values = getattr(settings, "ACCESSPATH_ROUTING", {})
        self.max_ramp_slope_percent = float(
            values.get("MAX_RAMP_SLOPE_PERCENT", self.DEFAULT_MAX_RAMP_SLOPE_PERCENT)
        )
        self.min_clear_width_mm = int(
            values.get("MIN_CLEAR_WIDTH_MM", self.DEFAULT_MIN_CLEAR_WIDTH_MM)
        )

    def reload(self):
        """Re-read settings (e.g. after an admin changes them)."""
        self._load_from_settings()

    @classmethod
    def _reset_for_tests(cls):
        cls._instance = None

    def __repr__(self):
        return (
            f"RoutingConfig(max_ramp_slope_percent={self.max_ramp_slope_percent}, "
            f"min_clear_width_mm={self.min_clear_width_mm})"
        )
