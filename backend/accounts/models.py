"""
User personal data — ER diagram part B (Figure 3 of the proposal).

Users come from django.contrib.auth (username, email, password hash, is_staff).
Only routing preferences are stored — never medical details (privacy NFR).
"""

from django.conf import settings
from django.db import models
from django.db.models import Q

from campus.models import Lift, Node, Obstacle, Path


class UserProfile(models.Model):
    """Personal details shown in the app. NSU email is the login (User.email); photo is optional."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    full_name = models.CharField(max_length=120, blank=True)
    student_id = models.CharField(max_length=20, blank=True)
    avatar = models.ImageField(upload_to="avatars/", blank=True)

    def __str__(self):
        return self.full_name or self.user.email or self.user.username


class MobilityProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="mobility_profile"
    )
    avoid_stairs = models.BooleanField(default=False)
    avoid_steep_ramps = models.BooleanField(default=False)
    requires_wheelchair_access = models.BooleanField(default=False)

    def __str__(self):
        return f"Mobility profile of {self.user}"


class FavouritePlace(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="favourite_places")
    node = models.ForeignKey(Node, on_delete=models.CASCADE, related_name="favourited_by")
    label = models.CharField(max_length=120, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "node"], name="unique_favourite_per_user")]


class SavedRoute(models.Model):
    """Only start and end are stored; the route is recalculated when opened."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="saved_routes")
    start_node = models.ForeignKey(Node, on_delete=models.CASCADE, related_name="+")
    end_node = models.ForeignKey(Node, on_delete=models.CASCADE, related_name="+")
    label = models.CharField(max_length=120, blank=True)


class ObstacleReport(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        VERIFIED = "verified", "Verified"
        REJECTED = "rejected", "Rejected"

    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="obstacle_reports")
    path = models.ForeignKey(Path, null=True, blank=True, on_delete=models.CASCADE, related_name="reports")
    lift = models.ForeignKey(Lift, null=True, blank=True, on_delete=models.CASCADE, related_name="reports")
    description = models.TextField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    obstacle = models.ForeignKey(Obstacle, null=True, blank=True, on_delete=models.SET_NULL, related_name="reports")
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="reports_reviewed"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                name="report_exactly_one_target",
                condition=(Q(path__isnull=False, lift__isnull=True) | Q(path__isnull=True, lift__isnull=False)),
            ),
            # A verified report must link to an obstacle.
            models.CheckConstraint(
                name="verified_report_has_obstacle",
                condition=~Q(status="verified") | Q(obstacle__isnull=False),
            ),
        ]

    def target(self):
        return self.path or self.lift

    def target_label(self) -> str:
        return self.path.friendly_name() if self.path_id else self.lift.name

    def __str__(self):
        return f"Report #{self.pk} by {self.reporter} on {self.target()} ({self.status})"
