from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import FileResponse, HttpResponse
from django.urls import include, path, re_path
from django.views.static import serve
from rest_framework.routers import DefaultRouter

from accounts import api as accounts_api
from campus import admin_api
from campus import api as campus_api

router = DefaultRouter()
router.register("favourites", accounts_api.FavouritePlaceViewSet, basename="favourite")
router.register("saved-routes", accounts_api.SavedRouteViewSet, basename="saved-route")
router.register("reports", accounts_api.ObstacleReportViewSet, basename="report")

admin.site.site_header = "AccessPath administration"
admin.site.site_title = "AccessPath admin"

api = [
    path("locations/", campus_api.locations),
    path("layers/", campus_api.layers),
    path("layers/<int:pk>/", campus_api.layer_detail),
    path("routes/", campus_api.calculate_route),
    path("obstacles/", campus_api.obstacles),
    path("obstacles/<int:pk>/resolve/", campus_api.resolve_obstacle),
    path("report-targets/", campus_api.report_targets),
    path("auth/register/", accounts_api.register),
    path("auth/login/", accounts_api.login),
    path("auth/logout/", accounts_api.logout),
    path("auth/me/", accounts_api.me),
    path("auth/password/change/", accounts_api.change_password),
    path("auth/password/reset/", accounts_api.password_reset),
    path("auth/password/reset/confirm/", accounts_api.password_reset_confirm),
    path("admin/stats/", admin_api.stats),
    path("admin/reports/", admin_api.reports),
    path("admin/reports/<int:pk>/<str:action>/", admin_api.review_report),
    path("admin/obstacles/", admin_api.obstacles),
    path("admin/users/", admin_api.users),
    path("admin/users/<int:pk>/", admin_api.update_user),
    path("profile/", accounts_api.profile),
    path("", include(router.urls)),
]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include(api)),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

# ---------------------------------------------------------------------------
# Pre-built React app (backend/frontend_build), so the whole project runs with
# Python only: http://127.0.0.1:8000/  (rebuild with `npm run build:django`)
# ---------------------------------------------------------------------------
FRONTEND_DIR = settings.BASE_DIR / "frontend_build"


def react_app(request):
    index = FRONTEND_DIR / "index.html"
    if not index.exists():
        return HttpResponse("Front end not built. Run `npm run build:django` in the frontend folder, "
                            "or use `npm run dev` and open http://localhost:5173.", status=404)
    return FileResponse(open(index, "rb"), content_type="text/html")


urlpatterns += [
    re_path(r"^assets/(?P<path>.*)$", serve, {"document_root": FRONTEND_DIR / "assets"}),
    re_path(r"^campus3d/(?P<path>.*)$", serve, {"document_root": FRONTEND_DIR / "campus3d", "show_indexes": False}),
    re_path(r"^brand/(?P<path>.*)$", serve, {"document_root": FRONTEND_DIR / "brand"}),
    re_path(r"^(?!api/|admin/|media/|static/|campus3d/|brand/).*$", react_app),  # React Router pages
]
