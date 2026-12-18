"""
DESIGN PATTERN 7 — PROXY (protection proxy)   [PATTERN: Proxy] definition
===========================================

ObstacleServiceProxy has exactly the same methods as ObstacleService and
stands in front of it. Every call is forwarded to the real service, but
write methods first check that the acting user is staff.

Security requirement: "Obstacle/map data should only be changeable by admins."
Putting the check in a proxy means:
  * the real ObstacleService stays focused on the obstacle rules,
  * the check cannot be forgotten by a new view or admin action, because the
    Facade only ever hands out the proxy,
  * read methods (used by routing for every user, including guests) pass straight through.
"""

from django.core.exceptions import PermissionDenied

from .obstacle_service import ObstacleService


class ObstacleServiceProxy:
    READ_METHODS = {"effective_obstacles", "blocked_path_ids", "effective_obstacle_on"}
    WRITE_METHODS = {"create_obstacle", "update_obstacle", "verify_report", "reject_report", "resolve_obstacle"}

    def __init__(self, user, real_service: ObstacleService | None = None):
        self._user = user
        self._real = real_service or ObstacleService()

    ACTION_WORDS = {"create_obstacle": "create obstacles", "update_obstacle": "change obstacles",
                    "verify_report": "verify reports", "reject_report": "reject reports",
                    "resolve_obstacle": "resolve obstacles"}

    def _require_staff(self, action):
        u = self._user
        if not (u is not None and u.is_authenticated and u.is_active and u.is_staff):
            raise PermissionDenied(f"Only administrators can {self.ACTION_WORDS.get(action, action)}.")

    # read: forwarded as-is
    def effective_obstacles(self, at=None):
        return self._real.effective_obstacles(at)

    def blocked_path_ids(self, at=None):
        return self._real.blocked_path_ids(at)

    def effective_obstacle_on(self, target, at=None):
        return self._real.effective_obstacle_on(target, at)

    # write: checked, then forwarded with the acting user as the admin
    def create_obstacle(self, target, data):
        self._require_staff("create_obstacle")
        return self._real.create_obstacle(target, data, self._user)

    def update_obstacle(self, obstacle):
        self._require_staff("update_obstacle")
        return self._real.update_obstacle(obstacle, self._user)

    def verify_report(self, report, existing=None):
        self._require_staff("verify_report")
        return self._real.verify_report(report, self._user, existing)

    def reject_report(self, report):
        self._require_staff("reject_report")
        return self._real.reject_report(report, self._user)

    def resolve_obstacle(self, obstacle):
        self._require_staff("resolve_obstacle")
        return self._real.resolve_obstacle(obstacle, self._user)
