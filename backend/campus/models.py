"""
Campus map models — ER diagram part A (Figure 2 of the proposal).

Building 1--* MapLayer 1--* Node, Node 1--* Path (from/to), Building 1--* Lift,
Lift 1--* Path (lift paths), Obstacle targets exactly one Path or Lift.
"""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone


class Building(models.Model):
    name = models.CharField(max_length=120)
    code = models.CharField(max_length=20, unique=True)
    description = models.TextField(blank=True)

    def __str__(self):
        return f"{self.code} – {self.name}"


class MapLayer(models.Model):
    class LayerType(models.TextChoices):
        CAMPUS = "campus", "Campus overview"
        FLOOR = "floor", "Building floor"

    building = models.ForeignKey(
        Building, null=True, blank=True, on_delete=models.CASCADE, related_name="layers"
    )
    layer_type = models.CharField(max_length=10, choices=LayerType.choices)
    level_number = models.IntegerField(null=True, blank=True)
    name = models.CharField(max_length=120)
    svg_file = models.FileField(upload_to="maps/", blank=True)
    canvas_width = models.PositiveIntegerField(default=1000)
    canvas_height = models.PositiveIntegerField(default=600)
    map_version = models.CharField(max_length=30, blank=True)

    class Meta:
        ordering = ["building__code", "level_number"]
        constraints = [
            # Floor layers need building + floor number; the campus overview has neither.
            models.CheckConstraint(
                name="maplayer_floor_has_building_and_level",
                condition=(
                    Q(layer_type="floor", building__isnull=False, level_number__isnull=False)
                    | Q(layer_type="campus", building__isnull=True, level_number__isnull=True)
                ),
            ),
        ]

    def __str__(self):
        return self.name


class Node(models.Model):
    class NodeType(models.TextChoices):
        ROOM = "room", "Room"
        ENTRANCE = "entrance", "Entrance"
        LIFT_STOP = "lift_stop", "Lift stop"
        JUNCTION = "junction", "Corridor junction"
        DOOR_THRESHOLD = "door_threshold", "Door threshold"
        STAIR_LANDING = "stair_landing", "Stair landing"
        OUTDOOR = "outdoor", "Outdoor point"

    map_layer = models.ForeignKey(MapLayer, on_delete=models.CASCADE, related_name="nodes")
    name = models.CharField(max_length=120)
    external_id = models.CharField(max_length=100, unique=True, null=True, blank=True)
    wing = models.CharField(max_length=20, blank=True)
    lift = models.ForeignKey("Lift", null=True, blank=True, on_delete=models.SET_NULL, related_name="stops")
    node_type = models.CharField(max_length=20, choices=NodeType.choices)
    x = models.DecimalField(max_digits=9, decimal_places=2)
    y = models.DecimalField(max_digits=9, decimal_places=2)
    is_searchable = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.name} ({self.map_layer})"


class Lift(models.Model):
    building = models.ForeignKey(Building, on_delete=models.CASCADE, related_name="lifts")
    name = models.CharField(max_length=120)

    def __str__(self):
        return f"{self.name} ({self.building.code})"


class Path(models.Model):
    class PathType(models.TextChoices):
        OUTDOOR = "outdoor", "Outdoor path"
        CORRIDOR = "corridor", "Corridor"
        DOOR = "door", "Door"
        LIFT = "lift", "Lift"
        RAMP = "ramp", "Ramp"
        STAIRS = "stairs", "Stairs"

    from_node = models.ForeignKey(Node, on_delete=models.CASCADE, related_name="outgoing_paths")
    to_node = models.ForeignKey(Node, on_delete=models.CASCADE, related_name="incoming_paths")
    path_type = models.CharField(max_length=10, choices=PathType.choices)
    distance_m = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    routing_cost = models.DecimalField(max_digits=12, decimal_places=4, null=True, blank=True)
    external_id = models.CharField(max_length=220, unique=True, null=True, blank=True)
    step_free = models.BooleanField(default=True, help_text="Modeled step-free passage; not a survey certification.")
    slope_percent = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    clear_width_mm = models.PositiveIntegerField(null=True, blank=True)
    accessibility_verified = models.BooleanField(default=False)
    is_bidirectional = models.BooleanField(default=True)
    lift = models.ForeignKey(
        Lift, null=True, blank=True, on_delete=models.CASCADE, related_name="paths"
    )

    class Meta:
        constraints = [
            models.CheckConstraint(name="path_distance_non_negative", condition=Q(distance_m__gte=0)),
            models.CheckConstraint(name="path_routing_cost_non_negative", condition=Q(routing_cost__gte=0)),
            models.CheckConstraint(name="path_has_distance_or_cost", condition=Q(distance_m__isnull=False) | Q(routing_cost__isnull=False)),
            # Lift paths require a lift reference; other path types must not have one.
            models.CheckConstraint(
                name="path_lift_reference_matches_type",
                condition=(Q(path_type="lift", lift__isnull=False) | (~Q(path_type="lift") & Q(lift__isnull=True))),
            ),
        ]

    def is_lift_path(self) -> bool:
        return self.path_type == self.PathType.LIFT

    def friendly_name(self) -> str:
        """How a visitor would describe this path, e.g. 'Ramp between SAC front and SAC main entrance'."""
        nice = lambda n: n.name if n.external_id or n.node_type != Node.NodeType.JUNCTION else "the corridor"  # noqa: E731
        if self.is_lift_path() and self.lift_id:
            return f"{self.lift.name} between {self.from_node.map_layer.name} and {self.to_node.map_layer.name}"
        return f"{self.get_path_type_display()} between {nice(self.from_node)} and {nice(self.to_node)}"

    def __str__(self):
        arrow = "↔" if self.is_bidirectional else "→"
        return f"{self.from_node.name} {arrow} {self.to_node.name} [{self.path_type}]"


class Obstacle(models.Model):
    class ObstacleType(models.TextChoices):
        LIFT_OUT_OF_ORDER = "lift_out_of_order", "Lift out of order"
        CORRIDOR_CLOSED = "corridor_closed", "Corridor closed"
        DOOR_LOCKED = "door_locked", "Door locked"
        CONSTRUCTION = "construction", "Construction work"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        RESOLVED = "resolved", "Resolved"

    class EndTimeKind(models.TextChoices):
        CONFIRMED = "confirmed", "Confirmed"
        ESTIMATED = "estimated", "Estimated"

    path = models.ForeignKey(Path, null=True, blank=True, on_delete=models.CASCADE, related_name="obstacles")
    lift = models.ForeignKey(Lift, null=True, blank=True, on_delete=models.CASCADE, related_name="obstacles")
    obstacle_type = models.CharField(max_length=30, choices=ObstacleType.choices)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE)
    start_time = models.DateTimeField(default=timezone.now)
    end_time = models.DateTimeField(null=True, blank=True)
    end_time_kind = models.CharField(
        max_length=10, choices=EndTimeKind.choices, default=EndTimeKind.ESTIMATED
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="obstacles_created"
    )
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT,
        related_name="obstacles_resolved",
    )
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            # Exactly one target: a Path XOR a Lift.
            models.CheckConstraint(
                name="obstacle_exactly_one_target",
                condition=(Q(path__isnull=False, lift__isnull=True) | Q(path__isnull=True, lift__isnull=False)),
            ),
        ]

    def clean(self):
        if bool(self.path_id) == bool(self.lift_id):
            raise ValidationError("An obstacle must target exactly one path or one lift.")

    def target(self):
        return self.path or self.lift

    def target_label(self) -> str:
        return self.path.friendly_name() if self.path_id else self.lift.name

    def is_effective(self, at=None) -> bool:
        """Active, started, and any *confirmed* end time not yet passed.
        An estimated end time never removes the blockage automatically."""
        at = at or timezone.now()
        if self.status != self.Status.ACTIVE or self.start_time > at:
            return False
        if self.end_time and self.end_time_kind == self.EndTimeKind.CONFIRMED and self.end_time <= at:
            return False
        return True

    @classmethod
    def effective_q(cls, at=None) -> Q:
        """The same rule as is_effective(), as a database filter."""
        at = at or timezone.now()
        return (
            Q(status=cls.Status.ACTIVE, start_time__lte=at)
            & ~Q(end_time_kind=cls.EndTimeKind.CONFIRMED, end_time__lte=at)
        )

    def __str__(self):
        return f"{self.get_obstacle_type_display()} on {self.target()}"
