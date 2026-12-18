"""
Admin dashboard API (staff only). Used by the in-app admin pages.

GET  /api/admin/stats/                      counts and chart data for the overview
GET  /api/admin/reports/?status=pending     obstacle reports to review          (UC-20, UC-21)
POST /api/admin/reports/<id>/verify/        {merge: true|false}
POST /api/admin/reports/<id>/reject/
GET  /api/admin/obstacles/                  active and recently resolved closures
POST /api/admin/obstacles/                  create a closure                     (UC-19)
POST /api/obstacles/<id>/resolve/           resolve (in campus/api.py)           (UC-22)
GET  /api/admin/users/                      people and roles
POST /api/admin/users/<id>/                 {role: "admin"|"student", active: bool}

Every change goes through AccessPathFacade, so the same rules and the
ObstacleServiceProxy permission check apply as in the Django admin.  [PATTERN: Facade]
"""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db.models import Count
from django.db.models.functions import TruncDate
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response

from accounts.models import ObstacleReport, UserProfile
from routing.adapters import ObstacleAdapter

from .models import Lift, Node, Obstacle, Path
from .services.facade import facade

User = get_user_model()


def _err(e):
    return Response({"detail": "; ".join(getattr(e, "messages", [str(e)]))}, status=status.HTTP_400_BAD_REQUEST)


def _person(u):
    p = UserProfile.objects.filter(user=u).first()
    return {"id": u.id, "email": u.email or u.username, "full_name": (p.full_name if p else "") or u.username}


@api_view(["GET"])
@permission_classes([IsAdminUser])
def stats(request):
    now = timezone.now()
    since = now - timedelta(days=13)
    per_day = dict(ObstacleReport.objects.filter(created_at__gte=since).annotate(d=TruncDate("created_at"))
                   .values_list("d").annotate(n=Count("id")).values_list("d", "n"))
    days = [(since + timedelta(days=i)).date() for i in range(14)]
    active = facade.current_closures(request.user)
    by_type = {}
    for c in active:
        by_type[c["type_label"]] = by_type.get(c["type_label"], 0) + 1
    paths = Path.objects.count()
    return Response({
        "users": User.objects.count(), "admins": User.objects.filter(is_staff=True).count(),
        "reports": {s: ObstacleReport.objects.filter(status=s).count() for s in ("pending", "verified", "rejected")},
        "closures_active": len(active), "places": Node.objects.filter(is_searchable=True).count(),
        "paths": paths, "paths_surveyed": Path.objects.filter(accessibility_verified=True).count(),
        "reports_per_day": [{"date": d.isoformat(), "count": per_day.get(d, 0)} for d in days],
        "closures_by_type": [{"type": k, "count": v} for k, v in by_type.items()],
    })


def _report_dict(r):
    existing = facade._obstacles(None).effective_obstacle_on(r.target()) if r.status == "pending" else None
    return {"id": r.id, "status": r.status, "description": r.description, "target_label": r.target_label(),
            "target_kind": "path" if r.path_id else "lift", "created_at": r.created_at.isoformat(),
            "reviewed_at": r.reviewed_at.isoformat() if r.reviewed_at else None,
            "reporter": _person(r.reporter),
            "reviewed_by": _person(r.reviewed_by) if r.reviewed_by else None,
            "existing_closure": ObstacleAdapter.to_dict(existing) if existing else None}


@api_view(["GET"])
@permission_classes([IsAdminUser])
def reports(request):
    qs = ObstacleReport.objects.select_related("reporter", "reviewed_by", "path__from_node", "path__to_node",
                                               "lift__building")
    if request.query_params.get("status"):
        qs = qs.filter(status=request.query_params["status"])
    return Response([_report_dict(r) for r in qs.order_by("-created_at")[:200]])


@api_view(["POST"])
@permission_classes([IsAdminUser])
def review_report(request, pk, action):
    if action not in ("verify", "reject"):
        return Response({"detail": "Unknown action."}, status=404)
    try:
        report = ObstacleReport.objects.get(pk=pk)
        if action == "verify":
            facade.verify_report(request.user, report, merge=bool(request.data.get("merge", True)))
        else:
            facade.reject_report(request.user, report)
    except ObstacleReport.DoesNotExist:
        return Response({"detail": "Report not found."}, status=404)
    except ValidationError as e:
        return _err(e)
    report.refresh_from_db()
    return Response(_report_dict(report))


@api_view(["GET", "POST"])
@permission_classes([IsAdminUser])
def obstacles(request):
    if request.method == "POST":
        d = request.data
        try:
            target = Lift.objects.get(pk=d["lift_id"]) if d.get("lift_id") else Path.objects.get(pk=d.get("path_id"))
        except (Lift.DoesNotExist, Path.DoesNotExist, ValueError, TypeError):
            return Response({"detail": "Choose a lift or a path."}, status=400)
        end = parse_datetime(d["end_time"]) if d.get("end_time") else None
        if end and timezone.is_naive(end):
            end = timezone.make_aware(end)
        try:
            o = facade.create_obstacle(request.user, target, {
                "obstacle_type": d.get("obstacle_type") or Obstacle.ObstacleType.OTHER,
                "description": (d.get("description") or "").strip(), "end_time": end,
                "end_time_kind": d.get("end_time_kind") or Obstacle.EndTimeKind.ESTIMATED})
        except ValidationError as e:
            return _err(e)
        return Response(ObstacleAdapter.to_dict(o), status=201)
    active = facade.current_closures(request.user)
    recent = Obstacle.objects.filter(status="resolved").select_related(
        "path__from_node", "path__to_node", "lift", "resolved_by").order_by("-resolved_at")[:15]
    return Response({"active": active,
                     "resolved": [{**ObstacleAdapter.to_dict(o), "resolved_at": o.resolved_at.isoformat() if o.resolved_at else None,
                                   "resolved_by": _person(o.resolved_by) if o.resolved_by else None} for o in recent],
                     "types": [{"value": v, "label": l} for v, l in Obstacle.ObstacleType.choices]})


@api_view(["GET"])
@permission_classes([IsAdminUser])
def users(request):
    out = []
    for u in User.objects.order_by("-is_staff", "date_joined"):
        p = UserProfile.objects.filter(user=u).first()
        out.append({**_person(u), "student_id": p.student_id if p else "", "role": "admin" if u.is_staff else "student",
                    "active": u.is_active, "date_joined": u.date_joined.isoformat(),
                    "avatar_url": request.build_absolute_uri(p.avatar.url) if p and p.avatar else None,
                    "reports": ObstacleReport.objects.filter(reporter=u).count(), "is_you": u == request.user})
    return Response(out)


@api_view(["POST"])
@permission_classes([IsAdminUser])
def update_user(request, pk):
    try:
        u = User.objects.get(pk=pk)
    except User.DoesNotExist:
        return Response({"detail": "User not found."}, status=404)
    if u == request.user:
        return Response({"detail": "You can't change your own role or access."}, status=400)
    if "role" in request.data:
        u.is_staff = request.data["role"] == "admin"
    if "active" in request.data:
        u.is_active = bool(request.data["active"])
    u.save()
    return Response({"detail": "Saved.", "role": "admin" if u.is_staff else "student", "active": u.is_active})
