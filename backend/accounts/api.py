"""
Account API (Registered User).

POST   /api/auth/register/                UC-08 Register (NSU email only)
POST   /api/auth/login/  /api/auth/logout/ UC-09 Log In / Log Out (token auth, rate-limited)
GET/PATCH/DELETE /api/auth/me/            profile (name, student ID, photo); delete account
POST   /api/auth/password/change/         change password
POST   /api/auth/password/reset/ + /confirm/  forgot password (link by email; printed in the terminal in development)
GET/PUT /api/profile/                      UC-10 Manage Mobility Profile
/api/favourites/                           UC-11 Manage Favourite Places
/api/saved-routes/  + /<id>/route/         UC-12 Manage Saved Routes, UC-13 Open Saved Route
/api/reports/                              UC-14 Submit Obstacle Report, UC-15 View Own Reports

Users only ever see and change their own data (querysets filtered by request.user).
"""

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ObjectDoesNotExist, ValidationError
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.authtoken.models import Token
from rest_framework.decorators import action, api_view, parser_classes, permission_classes, throttle_classes
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from campus.api import node_dict, validation_error_response
from campus.models import Node
from campus.services.facade import facade  # [PATTERN: Facade]
from routing.service import RouteRequestError

from .models import FavouritePlace, MobilityProfile, ObstacleReport, SavedRoute, UserProfile

User = get_user_model()


# ------------------------------------------------------------------ auth
class AuthThrottle(ScopedRateThrottle):
    scope_attr = "throttle_scope"


def is_nsu_email(email: str) -> bool:
    return (email or "").strip().lower().endswith("@" + settings.NSU_EMAIL_DOMAIN)


class RegisterSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=120)
    email = serializers.EmailField()
    student_id = serializers.CharField(max_length=20, required=False, allow_blank=True)
    password = serializers.CharField(write_only=True)

    def validate_email(self, v):
        v = v.strip().lower()
        if not is_nsu_email(v):
            raise serializers.ValidationError(f"Use your NSU email address (ending in @{settings.NSU_EMAIL_DOMAIN}).")
        if User.objects.filter(email__iexact=v).exists() or User.objects.filter(username__iexact=v).exists():
            raise serializers.ValidationError("An account with this email already exists. Sign in instead.")
        return v

    def validate_student_id(self, v):
        v = (v or "").strip()
        if v and (not v.isdigit() or not 7 <= len(v) <= 12):
            raise serializers.ValidationError("Student ID should be 7 to 12 digits.")
        return v

    def validate(self, data):
        try:
            validate_password(data["password"], User(username=data["email"], email=data["email"],
                                                     first_name=data["full_name"]))
        except ValidationError as e:
            raise serializers.ValidationError({"password": list(e.messages)})
        return data


def profile_of(user):
    return UserProfile.objects.get_or_create(user=user)[0]


def user_payload(user, request=None):
    p = profile_of(user)
    avatar = p.avatar.url if p.avatar else None
    if avatar and request is not None:
        avatar = request.build_absolute_uri(avatar)
    return {"id": user.id, "username": user.username, "email": user.email, "full_name": p.full_name,
            "student_id": p.student_id, "avatar_url": avatar, "is_staff": user.is_staff,
            "role": "admin" if user.is_staff else "student", "date_joined": user.date_joined.isoformat()}


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([AuthThrottle])
def register(request):
    s = RegisterSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    d = s.validated_data
    user = User.objects.create_user(username=d["email"], email=d["email"], password=d["password"])
    UserProfile.objects.create(user=user, full_name=d["full_name"].strip(), student_id=d.get("student_id", ""))
    MobilityProfile.objects.get_or_create(user=user)
    token, _ = Token.objects.get_or_create(user=user)
    return Response({"token": token.key, "user": user_payload(user, request)}, status=status.HTTP_201_CREATED)


register.cls.throttle_scope = "auth"


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([AuthThrottle])
def login(request):
    """Sign in with NSU email (or username, for the seeded admin) and password."""
    ident = (request.data.get("email") or request.data.get("username") or "").strip()
    if "@" in ident:
        match = User.objects.filter(email__iexact=ident).first()
        ident = match.username if match else ident
    user = authenticate(username=ident, password=request.data.get("password"))
    if user is None:
        return Response({"detail": "Email or password is incorrect."}, status=status.HTTP_400_BAD_REQUEST)
    token, _ = Token.objects.get_or_create(user=user)
    return Response({"token": token.key, "user": user_payload(user, request)})


login.cls.throttle_scope = "auth"


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def logout(request):
    Token.objects.filter(user=request.user).delete()
    return Response(status=status.HTTP_204_NO_CONTENT)


class ProfileUpdateSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=120, required=False)
    student_id = serializers.CharField(max_length=20, required=False, allow_blank=True)
    avatar = serializers.ImageField(required=False, allow_null=True)

    def validate_avatar(self, f):
        if f and f.size > 2 * 1024 * 1024:
            raise serializers.ValidationError("Photo must be 2 MB or smaller.")
        return f


@api_view(["GET", "PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
@parser_classes([JSONParser, MultiPartParser, FormParser])
def me(request):
    if request.method == "DELETE":
        if request.user.obstacles_created.exists() or request.user.obstacles_resolved.exists():
            return Response({"detail": "Administrator accounts with obstacle history cannot be deleted here."},
                            status=400)
        request.user.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    if request.method == "PATCH":
        s = ProfileUpdateSerializer(data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        p = profile_of(request.user)
        for k in ("full_name", "student_id"):
            if k in s.validated_data:
                setattr(p, k, s.validated_data[k].strip())
        if "avatar" in s.validated_data:
            if p.avatar:
                p.avatar.delete(save=False)
            p.avatar = s.validated_data["avatar"] or ""
        p.save()
    return Response(user_payload(request.user, request))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def change_password(request):
    user = request.user
    if not user.check_password(request.data.get("current_password", "")):
        return Response({"current_password": ["Current password is incorrect."]}, status=400)
    new = request.data.get("new_password", "")
    try:
        validate_password(new, user)
    except ValidationError as e:
        return Response({"new_password": list(e.messages)}, status=400)
    user.set_password(new)
    user.save()
    Token.objects.filter(user=user).delete()          # sign out other devices
    token = Token.objects.create(user=user)
    return Response({"token": token.key, "detail": "Password changed."})


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([AuthThrottle])
def password_reset(request):
    """Always answers the same way, so nobody can find out which emails have accounts."""
    email = (request.data.get("email") or "").strip().lower()
    user = User.objects.filter(email__iexact=email, is_active=True).first() if email else None
    body = {"detail": "If an account uses that email, a reset link has been sent to it."}
    if user:
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        link = f"{settings.FRONTEND_URL}/reset-password/{uid}/{default_token_generator.make_token(user)}"
        send_mail("Reset your AccessPath password",
                  f"Hello,\n\nOpen this link to choose a new password (valid for one hour):\n{link}\n\n"
                  "If you did not ask for this, ignore this email.", None, [user.email])
        if settings.DEBUG:
            body["dev_reset_link"] = link  # demo only: shown because there is no real mail server
    return Response(body)


password_reset.cls.throttle_scope = "auth"


@api_view(["POST"])
@permission_classes([AllowAny])
def password_reset_confirm(request):
    try:
        user = User.objects.get(pk=force_str(urlsafe_base64_decode(request.data.get("uid", ""))))
    except (User.DoesNotExist, ValueError, TypeError, OverflowError):
        user = None
    if user is None or not default_token_generator.check_token(user, request.data.get("token", "")):
        return Response({"detail": "This reset link is invalid or has expired. Ask for a new one."}, status=400)
    new = request.data.get("new_password", "")
    try:
        validate_password(new, user)
    except ValidationError as e:
        return Response({"new_password": list(e.messages)}, status=400)
    user.set_password(new)
    user.save()
    Token.objects.filter(user=user).delete()
    return Response({"detail": "Password changed. You can sign in now."})


# ------------------------------------------------------------- profile
class MobilityProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = MobilityProfile
        fields = ("avoid_stairs", "avoid_steep_ramps", "requires_wheelchair_access")


@api_view(["GET", "PUT"])
@permission_classes([IsAuthenticated])
def profile(request):
    obj, _ = MobilityProfile.objects.get_or_create(user=request.user)
    if request.method == "PUT":
        s = MobilityProfileSerializer(obj, data=request.data)
        s.is_valid(raise_exception=True)
        s.save()
    return Response(MobilityProfileSerializer(obj).data)


# ---------------------------------------------------------- favourites
class FavouritePlaceSerializer(serializers.ModelSerializer):
    node_id = serializers.PrimaryKeyRelatedField(source="node", queryset=Node.objects.all())
    node = serializers.SerializerMethodField()

    class Meta:
        model = FavouritePlace
        fields = ("id", "node_id", "node", "label")

    def get_node(self, obj):
        return node_dict(obj.node)

    def validate_node_id(self, node):
        user = self.context["request"].user
        if FavouritePlace.objects.filter(user=user, node=node).exists():
            raise serializers.ValidationError("Already in your favourites.")
        return node


class OwnedViewSet(mixins.ListModelMixin, mixins.CreateModelMixin, mixins.RetrieveModelMixin,
                   mixins.DestroyModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsAuthenticated]
    model = None

    def get_queryset(self):
        return self.model.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class FavouritePlaceViewSet(OwnedViewSet):
    model = FavouritePlace
    serializer_class = FavouritePlaceSerializer

    def get_queryset(self):
        return super().get_queryset().select_related("node__map_layer__building")


# --------------------------------------------------------- saved routes
class SavedRouteSerializer(serializers.ModelSerializer):
    start_node_id = serializers.PrimaryKeyRelatedField(source="start_node", queryset=Node.objects.all())
    end_node_id = serializers.PrimaryKeyRelatedField(source="end_node", queryset=Node.objects.all())
    start_name = serializers.CharField(source="start_node.name", read_only=True)
    end_name = serializers.CharField(source="end_node.name", read_only=True)

    class Meta:
        model = SavedRoute
        fields = ("id", "start_node_id", "end_node_id", "start_name", "end_name", "label")


class SavedRouteViewSet(OwnedViewSet):
    model = SavedRoute
    serializer_class = SavedRouteSerializer

    @action(detail=True, methods=["get", "post"])
    def route(self, request, pk=None):
        """Recalculate the saved route now, with current obstacles (never an old stored path)."""
        overrides = {k: request.data.get(k) for k in
                     ("avoid_stairs", "avoid_steep_ramps", "requires_wheelchair_access")} \
            if request.method == "POST" else None
        try:
            return Response(facade.open_saved_route(request.user, self.get_object(), overrides))
        except RouteRequestError as e:
            return Response({"detail": str(e)}, status=400)


# --------------------------------------------------------------- reports
class ObstacleReportSerializer(serializers.ModelSerializer):
    path_id = serializers.IntegerField(required=False, allow_null=True)
    lift_id = serializers.IntegerField(required=False, allow_null=True)
    target_label = serializers.SerializerMethodField()

    class Meta:
        model = ObstacleReport
        fields = ("id", "path_id", "lift_id", "target_label", "description", "status",
                  "created_at", "reviewed_at")
        read_only_fields = ("status", "created_at", "reviewed_at")

    def get_target_label(self, obj):
        return obj.target_label()


class ObstacleReportViewSet(mixins.ListModelMixin, mixins.CreateModelMixin, mixins.RetrieveModelMixin,
                            viewsets.GenericViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = ObstacleReportSerializer

    def get_queryset(self):
        return ObstacleReport.objects.filter(reporter=self.request.user).select_related(
            "path__from_node", "path__to_node", "lift__building")

    def create(self, request, *args, **kwargs):
        s = self.get_serializer(data=request.data)
        s.is_valid(raise_exception=True)
        try:
            report = facade.submit_report(request.user, s.validated_data.get("description"),
                                          path_id=s.validated_data.get("path_id"),
                                          lift_id=s.validated_data.get("lift_id"))
        except ValidationError as e:
            return validation_error_response(e)
        except ObjectDoesNotExist:
            return Response({"detail": "That path or lift does not exist."}, status=400)
        return Response(self.get_serializer(report).data, status=status.HTTP_201_CREATED)
