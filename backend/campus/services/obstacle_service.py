"""
ObstacleService (Figure 9): the one place where obstacle rules live.

Read side  : effective_obstacles(at), blocked_path_ids(at)
Write side : create_obstacle, update_obstacle, verify_report, reject_report, resolve_obstacle

Callers never use this class directly for writes: they go through
AccessPathFacade, which wraps it in ObstacleServiceProxy (permission check).
"""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from campus.models import Lift, Obstacle, Path


class ObstacleService:
    # ------------------------------------------------------------------ read
    def effective_obstacles(self, at=None):
        at = at or timezone.now()
        return (
            Obstacle.objects.filter(Obstacle.effective_q(at))
            .select_related("path__from_node", "path__to_node", "lift__building")
            .order_by("start_time")
        )

    def blocked_path_ids(self, at=None) -> set[int]:
        """Paths with an effective obstacle on the path itself, or on the lift it uses."""
        effective = self.effective_obstacles(at)
        blocked_paths = effective.filter(path__isnull=False).values_list("path_id", flat=True)
        blocked_lifts = effective.filter(lift__isnull=False).values_list("lift_id", flat=True)
        return set(
            Path.objects.filter(Q(id__in=blocked_paths) | Q(lift_id__in=blocked_lifts) |
                                Q(from_node__lift_id__in=blocked_lifts) | Q(to_node__lift_id__in=blocked_lifts))
            .values_list("id", flat=True)
        )

    def effective_obstacle_on(self, target, at=None):
        qs = self.effective_obstacles(at)
        qs = qs.filter(path=target) if isinstance(target, Path) else qs.filter(lift=target)
        return qs.first()

    # ----------------------------------------------------------------- write
    @staticmethod
    def _validate(obstacle):
        obstacle.clean()
        if obstacle.end_time and obstacle.end_time <= obstacle.start_time:
            raise ValidationError("End time must be after start time.")

    @transaction.atomic
    def create_obstacle(self, target, data: dict, admin) -> Obstacle:
        if not isinstance(target, (Path, Lift)):
            raise ValidationError("An obstacle must target a path or a lift.")
        obstacle = Obstacle(
            path=target if isinstance(target, Path) else None,
            lift=target if isinstance(target, Lift) else None,
            obstacle_type=data.get("obstacle_type", Obstacle.ObstacleType.OTHER),
            description=data.get("description", ""),
            start_time=data.get("start_time") or timezone.now(),
            end_time=data.get("end_time"),
            end_time_kind=data.get("end_time_kind", Obstacle.EndTimeKind.ESTIMATED),
            created_by=admin,
        )
        self._validate(obstacle)
        obstacle.save()
        return obstacle

    @transaction.atomic
    def update_obstacle(self, obstacle: Obstacle, admin) -> Obstacle:
        """Used by the admin change form; resolution must go through resolve_obstacle."""
        if obstacle.status == Obstacle.Status.RESOLVED and not obstacle.resolved_at:
            obstacle.resolved_by, obstacle.resolved_at = admin, timezone.now()
        self._validate(obstacle)
        obstacle.save()
        return obstacle

    @transaction.atomic
    def verify_report(self, report, admin, existing: Obstacle | None = None) -> Obstacle:
        """Confirm a Pending report: link to an effective obstacle on the same target,
        or create a new one. Report and existing obstacle are row-locked and rechecked."""
        from accounts.models import ObstacleReport
        report = ObstacleReport.objects.select_for_update().get(pk=report.pk)
        if report.status != ObstacleReport.Status.PENDING:
            raise ValidationError(f"Report #{report.pk} is already {report.status}.")

        if existing is not None:
            existing = Obstacle.objects.select_for_update().get(pk=existing.pk)
            same_target = (existing.path_id == report.path_id and existing.lift_id == report.lift_id)
            if not same_target:
                raise ValidationError("The existing obstacle has a different target.")
            if not existing.is_effective():
                raise ValidationError("The existing obstacle is no longer effective.")
            obstacle = existing
        else:
            obstacle = self.create_obstacle(
                report.target(),
                {"obstacle_type": (Obstacle.ObstacleType.LIFT_OUT_OF_ORDER if report.lift_id
                                   else Obstacle.ObstacleType.OTHER),
                 "description": f"From user report #{report.pk}: {report.description}"},
                admin,
            )

        report.status = ObstacleReport.Status.VERIFIED
        report.obstacle = obstacle
        report.reviewed_by, report.reviewed_at = admin, timezone.now()
        report.save()
        return obstacle

    @transaction.atomic
    def reject_report(self, report, admin) -> None:
        from accounts.models import ObstacleReport
        report = ObstacleReport.objects.select_for_update().get(pk=report.pk)
        if report.status != ObstacleReport.Status.PENDING:
            raise ValidationError(f"Report #{report.pk} is already {report.status}.")
        report.status = ObstacleReport.Status.REJECTED
        report.reviewed_by, report.reviewed_at = admin, timezone.now()
        report.save()

    @transaction.atomic
    def resolve_obstacle(self, obstacle: Obstacle, admin) -> None:
        obstacle = Obstacle.objects.select_for_update().get(pk=obstacle.pk)
        if obstacle.status == Obstacle.Status.RESOLVED:
            return
        obstacle.status = Obstacle.Status.RESOLVED
        obstacle.resolved_by, obstacle.resolved_at = admin, timezone.now()
        obstacle.save()
