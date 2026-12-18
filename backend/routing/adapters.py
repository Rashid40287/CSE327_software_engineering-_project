"""
DESIGN PATTERN 5 — ADAPTER   [PATTERN: Adapter] definition
==========================

Two places where one part of the system expects a different interface
from the one another part provides:

1. MobilityProfileAdapter
   The database stores a MobilityProfile (user, avoid_stairs, ...).
   RouteService expects a RouteRequest (start, end, needs).
   The adapter wraps the profile and exposes to_route_request(), applying
   one-off overrides without changing the saved profile (FR: "can be changed
   during a search without affecting the saved profile").

2. RouteResultAdapter / ObstacleAdapter
   RouteService returns Python objects (RouteResult, RouteSegment, Django models).
   The React client expects plain JSON: per-floor polylines in SVG coordinates
   plus text directions. The adapter converts one into the other, so neither
   the routing engine nor the front end depends on the other's format.
"""

from .service import RouteRequest


class MobilityProfileAdapter:
    NEED_FIELDS = ("avoid_stairs", "avoid_steep_ramps", "requires_wheelchair_access")

    def __init__(self, profile=None):
        self.profile = profile  # may be None for guests

    def needs(self) -> dict:
        return {f: bool(getattr(self.profile, f, False)) for f in self.NEED_FIELDS}

    def to_route_request(self, start_node_id, end_node_id, overrides=None) -> RouteRequest:
        needs = self.needs()
        for key, value in (overrides or {}).items():
            if key in self.NEED_FIELDS and value is not None:
                needs[key] = bool(value)
        if needs["requires_wheelchair_access"]:
            needs["avoid_stairs"] = True  # wheelchair access always implies step-free
        return RouteRequest(start_node_id=int(start_node_id), end_node_id=int(end_node_id), **needs)


class ObstacleAdapter:
    @staticmethod
    def to_dict(o) -> dict:
        target = o.path if o.path_id else o.lift
        return {
            "id": o.id,
            "type": o.obstacle_type,
            "type_label": o.get_obstacle_type_display(),
            "description": o.description,
            "target_kind": "path" if o.path_id else "lift",
            "target_label": o.target_label(),
            "start_time": o.start_time.isoformat(),
            "end_time": o.end_time.isoformat() if o.end_time else None,
            "end_time_kind": o.end_time_kind,
        }


class RouteResultAdapter:
    @staticmethod
    def _layer(layer) -> dict:
        return {
            "id": layer.id,
            "name": layer.name,
            "layer_type": layer.layer_type,
            "building_code": layer.building.code if layer.building_id else None,
            "level_number": layer.level_number,
            "svg_url": layer.svg_file.url if layer.svg_file else None,
            "building_name": layer.building.name if layer.building_id else None,
            "canvas": {"width": layer.canvas_width, "height": layer.canvas_height},
            "map_version": layer.map_version,
        }

    @staticmethod
    def _point(node) -> dict:
        return {"node_id": node.id, "name": node.name, "x": float(node.x), "y": float(node.y),
                "node_type": node.node_type, "external_id": node.external_id}

    @staticmethod
    def _endpoint(node):
        if node is None:
            return None
        return {"id": node.id, "name": node.name, "layer_id": node.map_layer_id,
                "layer_name": node.map_layer.name, "external_id": node.external_id}

    @classmethod
    def _segment(cls, seg) -> dict:
        points = [cls._point(seg.entry_node)] if seg.entry_node else []
        for step in seg.steps:
            if step.path is None:
                continue
            for node in step.nodes:
                if node.map_layer_id == seg.map_layer.id and (not points or points[-1]["node_id"] != node.id):
                    points.append(cls._point(node))
        steps = [{"instruction": s.instruction,
                  "path_type": s.path.path_type if s.path else "arrive",
                  "path_id": s.path.id if s.path else None,
                  "distance_m": s.distance_m,
                  "path_ids": [p.id for p in [s.path, *s.extra_paths] if p is not None],
                  "to_node_id": s.to_node.id if s.to_node else None,
                  "reversed": s.reversed} for s in seg.steps]
        return {"layer": cls._layer(seg.map_layer), "points": points, "steps": steps,
                "directions": seg.directions}

    @classmethod
    def to_dict(cls, result) -> dict:
        r = result.request
        return {
            "found": result.found,
            "mode": result.strategy_mode,
            "needs": {"avoid_stairs": r.avoid_stairs, "avoid_steep_ramps": r.avoid_steep_ramps,
                      "requires_wheelchair_access": r.requires_wheelchair_access},
            "start_node_id": r.start_node_id,
            "end_node_id": r.end_node_id,
            "start": cls._endpoint(result.start_node), "end": cls._endpoint(result.end_node),
            "total_distance_m": result.total_distance_m,
            "routing_cost": result.routing_cost,
            "cost_unit": result.cost_unit,
            "segments": [cls._segment(s) for s in result.segments],
            "closures": [ObstacleAdapter.to_dict(o) for o in result.effective_obstacles],
            "message": result.message,
            "search_ms": round(result.search_ms, 2) if result.search_ms is not None else None,
            # how many paths on this route have not been surveyed yet (shown as a caution in the app)
            "unverified_paths": sum(1 for s in result.segments for p in s.paths if not p.accessibility_verified),
        }
