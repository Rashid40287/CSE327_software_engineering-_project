"""
Public routing API (Route User = guest or registered user).

GET  /api/locations/?q=SAC         UC-01 Search Location
GET  /api/layers/                   list of map layers (campus + floors)
GET  /api/layers/<id>/              one layer's nodes + paths, for drawing the SVG map
POST /api/routes/                   UC-04 Calculate Accessible Route (+ UC-07 no-route message)
GET  /api/obstacles/                UC-06 View Current Obstacles
GET  /api/report-targets/           lifts and paths a user can report an obstacle on
"""

from django.core.exceptions import ValidationError
from rest_framework import serializers, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from routing.service import RouteRequestError

from .models import Lift, MapLayer, Node, Obstacle, Path
# [PATTERN: Facade] every view below talks to the facade only, never to services or models for business rules
from .services.facade import facade


def node_dict(n):
    layer = n.map_layer
    return {
        "id": n.id, "name": n.name, "node_type": n.node_type, "x": float(n.x), "y": float(n.y),
        "external_id": n.external_id, "wing": n.wing, "is_searchable": n.is_searchable, "layer_id": layer.id, "layer_name": layer.name,
        "building_code": layer.building.code if layer.building_id else None,
        "level_number": layer.level_number,
    }


def layer_dict(layer):
    return {
        "id": layer.id, "name": layer.name, "layer_type": layer.layer_type,
        "building_code": layer.building.code if layer.building_id else None,
        "building_name": layer.building.name if layer.building_id else None,
        "level_number": layer.level_number,
        "svg_url": layer.svg_file.url if layer.svg_file else None,
        "canvas": {"width": layer.canvas_width, "height": layer.canvas_height},
        "map_version": layer.map_version,
    }


@api_view(["GET"])
@permission_classes([AllowAny])
def locations(request):
    return Response([node_dict(n) for n in facade.search_locations(request.query_params.get("q", ""))])


@api_view(["GET"])
@permission_classes([AllowAny])
def layers(request):
    qs = MapLayer.objects.select_related("building").order_by("layer_type", "building__code", "level_number")
    return Response([layer_dict(l) for l in qs])


@api_view(["GET"])
@permission_classes([AllowAny])
def layer_detail(request, pk):
    try:
        layer = MapLayer.objects.select_related("building").get(pk=pk)
    except MapLayer.DoesNotExist:
        return Response({"detail": "Map layer not found."}, status=404)
    nodes = list(layer.nodes.select_related("map_layer__building"))
    ids = {n.id for n in nodes}
    paths = Path.objects.filter(from_node_id__in=ids).select_related("to_node__map_layer") | \
        Path.objects.filter(to_node_id__in=ids).select_related("to_node__map_layer")
    path_list = []
    for p in paths.distinct():
        inside = p.from_node_id in ids and p.to_node_id in ids
        path_list.append({
            "id": p.id, "from_node_id": p.from_node_id, "to_node_id": p.to_node_id,
            "path_type": p.path_type, "distance_m": float(p.distance_m) if p.distance_m is not None else None,
            "routing_cost": float(p.routing_cost) if p.routing_cost is not None else None, "step_free": p.step_free,
            "same_layer": inside,
        })
    blocked = facade._obstacles(request.user).blocked_path_ids()
    for p in path_list:
        p["blocked"] = p["id"] in blocked
    return Response({**layer_dict(layer), "nodes": [node_dict(n) for n in nodes], "paths": path_list})


class RouteRequestSerializer(serializers.Serializer):
    start_node_id = serializers.IntegerField()
    end_node_id = serializers.IntegerField()
    avoid_stairs = serializers.BooleanField(required=False, allow_null=True, default=None)
    avoid_steep_ramps = serializers.BooleanField(required=False, allow_null=True, default=None)
    requires_wheelchair_access = serializers.BooleanField(required=False, allow_null=True, default=None)
    use_profile = serializers.BooleanField(required=False, default=True)


@api_view(["POST"])
@permission_classes([AllowAny])
def calculate_route(request):
    s = RouteRequestSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    d = s.validated_data
    overrides = {k: d[k] for k in ("avoid_stairs", "avoid_steep_ramps", "requires_wheelchair_access")}
    try:
        result = facade.plan_route(request.user, d["start_node_id"], d["end_node_id"], overrides,
                                   use_profile=d["use_profile"])
    except RouteRequestError as e:
        return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(result)


@api_view(["GET"])
@permission_classes([AllowAny])
def obstacles(request):
    return Response(facade.current_closures(request.user))


@api_view(["GET"])
@permission_classes([AllowAny])
def report_targets(request):
    """Things a user can report, named the way a visitor would describe them."""
    hidden = {"junction", "lift_stop", "stair_landing"}

    lifts = [{"id": l.id, "label": l.name, "layer_name": l.building.name}
             for l in Lift.objects.select_related("building").order_by("building__code", "name")]
    paths = []
    for p in (Path.objects.exclude(path_type="lift")
              .select_related("from_node__map_layer", "to_node__map_layer").order_by("from_node__map_layer_id", "id")):
        a, b = p.from_node, p.to_node
        if not p.external_id and p.path_type == "corridor" and a.node_type in hidden and b.node_type in hidden:
            continue  # plain corridor pieces: report the door or room instead
        paths.append({"id": p.id, "label": p.friendly_name(),
                      "layer_name": b.map_layer.name if a.map_layer.layer_type == "campus" else a.map_layer.name})
    return Response({"lifts": lifts, "paths": paths})


@api_view(["POST"])
@permission_classes([AllowAny])
def resolve_obstacle(request, pk):
    """Admins can resolve from the API too. Anyone else is stopped by the Proxy (403)."""
    try:
        obstacle = Obstacle.objects.get(pk=pk)
    except Obstacle.DoesNotExist:
        return Response({"detail": "Obstacle not found."}, status=404)
    facade.resolve_obstacle(request.user, obstacle)  # [PATTERN: Proxy] raises PermissionDenied -> 403
    return Response({"detail": "Obstacle resolved."})


def validation_error_response(e: ValidationError):
    return Response({"detail": "; ".join(e.messages)}, status=status.HTTP_400_BAD_REQUEST)
