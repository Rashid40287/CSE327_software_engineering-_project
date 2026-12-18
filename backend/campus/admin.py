"""
Session 1: plain registration of the map data so administrators can manage it
(UC-16 Manage Buildings and Map Layers, UC-17 Nodes and Paths, UC-18 Lifts).

Session 3 replaces ObstacleAdmin's save/resolve with calls to ObstacleService
(through the Facade + Proxy), so the obstacle rules cannot be skipped.
"""

from django import forms
from django.contrib import admin, messages

from .models import Building, Lift, MapLayer, Node, Obstacle, Path


class MapLayerInline(admin.TabularInline):
    model = MapLayer
    extra = 0


@admin.register(Building)
class BuildingAdmin(admin.ModelAdmin):
    list_display = ("code", "name")
    search_fields = ("code", "name")
    inlines = [MapLayerInline]


@admin.register(MapLayer)
class MapLayerAdmin(admin.ModelAdmin):
    list_display = ("name", "layer_type", "building", "level_number")
    list_filter = ("layer_type", "building")


@admin.register(Node)
class NodeAdmin(admin.ModelAdmin):
    list_display = ("name", "node_type", "map_layer", "is_searchable")
    list_filter = ("node_type", "map_layer", "is_searchable")
    search_fields = ("name", "external_id")


@admin.register(Path)
class PathAdmin(admin.ModelAdmin):
    list_display = ("__str__", "path_type", "step_free", "distance_m", "routing_cost", "slope_percent", "clear_width_mm", "accessibility_verified")
    list_filter = ("path_type", "accessibility_verified", "is_bidirectional")
    autocomplete_fields = ("from_node", "to_node")


@admin.register(Lift)
class LiftAdmin(admin.ModelAdmin):
    list_display = ("name", "building")
    list_filter = ("building",)


class ObstacleForm(forms.ModelForm):
    class Meta:
        model = Obstacle
        fields = "__all__"

    def clean(self):
        data = super().clean()
        if bool(data.get("path")) == bool(data.get("lift")):
            raise forms.ValidationError("Choose exactly one path OR one lift.")
        if data.get("end_time") and data.get("start_time") and data["end_time"] <= data["start_time"]:
            raise forms.ValidationError("End time must be after start time.")
        return data


@admin.register(Obstacle)
class ObstacleAdmin(admin.ModelAdmin):
    """UC-19 Create Obstacle or Closure, UC-22 Resolve Obstacle.
    Never writes obstacle rows itself: everything goes through the Facade -> Proxy -> ObstacleService."""

    form = ObstacleForm
    list_display = ("__str__", "status", "start_time", "end_time", "end_time_kind", "effective_now")
    list_filter = ("status", "obstacle_type")
    fields = ("path", "lift", "obstacle_type", "description", "start_time", "end_time", "end_time_kind",
              "status", "created_by", "resolved_by", "resolved_at")
    readonly_fields = ("status", "created_by", "resolved_by", "resolved_at")
    raw_id_fields = ("path",)
    actions = ["resolve_selected"]

    @admin.display(boolean=True, description="Effective now")
    def effective_now(self, obj):
        return obj.is_effective()

    def save_model(self, request, obj, form, change):
        from django.core.exceptions import ValidationError
        from .services.facade import facade  # [PATTERN: Facade]
        try:
            if change:
                facade.update_obstacle(request.user, obj)
            else:
                data = {k: form.cleaned_data.get(k) for k in
                        ("obstacle_type", "description", "start_time", "end_time", "end_time_kind")}
                created = facade.create_obstacle(request.user, obj.path or obj.lift, data)
                obj.pk = created.pk
        except ValidationError as e:
            self.message_user(request, "; ".join(e.messages), level=messages.ERROR)

    @admin.action(description="Resolve selected obstacles")
    def resolve_selected(self, request, queryset):
        from .services.facade import facade  # [PATTERN: Facade]
        for obstacle in queryset:
            facade.resolve_obstacle(request.user, obstacle)
        self.message_user(request, f"Resolved {queryset.count()} obstacle(s). Affected paths reopen only "
                                   f"if no other effective obstacle remains on the path or its lift.")
