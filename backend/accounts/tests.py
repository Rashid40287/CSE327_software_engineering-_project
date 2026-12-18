"""Session 3 tests: Proxy, Facade, admin workflow and the REST API."""

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from campus.models import Lift, MapLayer, Node, Obstacle, Path
from campus.services.facade import facade
from campus.services.proxy import ObstacleServiceProxy

from .models import ObstacleReport

User = get_user_model()


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)
        cls.admin = User.objects.get(username="admin")
        cls.alice = User.objects.create_user("alice", password="S3cure-pass!x")
        cls.bob = User.objects.create_user("bob", password="S3cure-pass!x")

    def n(self, name):
        return Node.objects.get(name=name).id


class ProxyTests(Base):
    def test_normal_user_cannot_write(self):
        proxy = ObstacleServiceProxy(self.alice)
        with self.assertRaises(PermissionDenied):
            proxy.create_obstacle(Lift.objects.first(), {"obstacle_type": "other"})
        with self.assertRaises(PermissionDenied):
            proxy.resolve_obstacle(Obstacle.objects.first())

    def test_reads_allowed_for_anyone(self):
        self.assertTrue(ObstacleServiceProxy(None).blocked_path_ids())

    def test_staff_can_write(self):
        o = ObstacleServiceProxy(self.admin).create_obstacle(Path.objects.first(), {"obstacle_type": "other"})
        self.assertEqual(o.created_by, self.admin)


class FacadeWorkflowTests(Base):
    def test_report_is_pending_and_does_not_affect_routing(self):
        corridor = Path.objects.filter(path_type="corridor").first()
        before = facade._obstacles(None).blocked_path_ids()
        r = facade.submit_report(self.alice, "Boxes block the corridor", path_id=corridor.id)
        self.assertEqual(r.status, ObstacleReport.Status.PENDING)
        self.assertEqual(facade._obstacles(None).blocked_path_ids(), before)

    def test_verify_creates_obstacle_then_resolve_reopens(self):
        corridor = Path.objects.filter(path_type="corridor").first()
        r = facade.submit_report(self.alice, "Closed", path_id=corridor.id)
        o = facade.verify_report(self.admin, r)
        self.assertIn(corridor.id, facade._obstacles(None).blocked_path_ids())
        facade.resolve_obstacle(self.admin, o)
        self.assertNotIn(corridor.id, facade._obstacles(None).blocked_path_ids())

    def test_verify_merges_into_existing_effective_obstacle(self):
        lift_b = Lift.objects.get(name="SAC Lift B")
        existing = Obstacle.objects.get(lift=lift_b)
        r = facade.submit_report(self.alice, "Lift B still broken", lift_id=lift_b.id)
        self.assertEqual(facade.verify_report(self.admin, r, merge=True), existing)
        self.assertEqual(Obstacle.objects.filter(lift=lift_b).count(), 1)

    def test_cannot_review_twice_or_as_user(self):
        r = facade.submit_report(self.alice, "x", lift_id=Lift.objects.first().id)
        with self.assertRaises(PermissionDenied):
            facade.reject_report(self.alice, r)
        facade.reject_report(self.admin, r)
        with self.assertRaises(ValidationError):
            facade.verify_report(self.admin, r)

    def test_path_stays_blocked_while_its_lift_has_another_obstacle(self):
        lift_b = Lift.objects.get(name="SAC Lift B")
        lift_path = lift_b.paths.first()
        on_path = facade.create_obstacle(self.admin, lift_path, {"obstacle_type": "other"})
        facade.resolve_obstacle(self.admin, on_path)
        self.assertIn(lift_path.id, facade._obstacles(None).blocked_path_ids())  # lift obstacle remains

    def test_report_needs_exactly_one_target(self):
        with self.assertRaises(ValidationError):
            facade.submit_report(self.alice, "x")


class ApiTests(Base):
    def setUp(self):
        self.c = APIClient()

    def login(self, user):
        token = self.c.post("/api/auth/login/", {"username": user.username, "password": "S3cure-pass!x"}).data["token"]
        self.c.credentials(HTTP_AUTHORIZATION=f"Token {token}")

    def test_search(self):
        names = [n["name"] for n in self.c.get("/api/locations/?q=SAC").data]
        self.assertIn("SAC 310", names)

    def test_guest_route_and_no_route(self):
        ok = self.c.post("/api/routes/", {"start_node_id": self.n("Central Plaza"),
                                          "end_node_id": self.n("SAC 310"), "avoid_stairs": True}, format="json")
        self.assertTrue(ok.data["found"])
        self.assertIsNotNone(ok.data["search_ms"])  # timing reaches through both decorators
        no =self.c.post("/api/routes/", {"start_node_id": self.n("Central Plaza"), "end_node_id": self.n("NAC 210"),
                                          "avoid_stairs": True, "avoid_steep_ramps": True}, format="json")
        self.assertFalse(no.data["found"])
        self.assertEqual(len(no.data["closures"]), 1)

    def test_layer_detail_for_map(self):
        layer_id = Node.objects.get(name="SAC 310").map_layer_id
        d = self.c.get(f"/api/layers/{layer_id}/").data
        self.assertTrue(d["nodes"] and d["paths"])

    def test_register_profile_used_for_routes(self):
        r = self.c.post("/api/auth/register/", {"full_name": "Carol Khan", "email": "carol@northsouth.edu",
                                                "password": "An0ther-good-pass"})
        self.assertEqual(r.status_code, 201)
        self.c.credentials(HTTP_AUTHORIZATION=f"Token {r.data['token']}")
        self.c.put("/api/profile/", {"avoid_stairs": True, "avoid_steep_ramps": False,
                                     "requires_wheelchair_access": False}, format="json")
        route = self.c.post("/api/routes/", {"start_node_id": self.n("Central Plaza"),
                                             "end_node_id": self.n("SAC 310")}, format="json")
        self.assertEqual(route.data["mode"], "step_free")
        # one-off override without changing the profile
        route = self.c.post("/api/routes/", {"start_node_id": self.n("Central Plaza"),
                                             "end_node_id": self.n("SAC 310"), "avoid_stairs": False}, format="json")
        self.assertEqual(route.data["mode"], "shortest")
        self.assertTrue(self.c.get("/api/profile/").data["avoid_stairs"])

    def test_saved_route_recalculates_and_is_private(self):
        self.login(self.alice)
        sr = self.c.post("/api/saved-routes/", {"start_node_id": self.n("Central Plaza"),
                                                "end_node_id": self.n("SAC 205"), "label": "Class"}, format="json")
        self.assertEqual(sr.status_code, 201)
        self.assertTrue(self.c.get(f"/api/saved-routes/{sr.data['id']}/route/").data["found"])
        self.login(self.bob)
        self.assertEqual(self.c.get(f"/api/saved-routes/{sr.data['id']}/").status_code, 404)
        self.assertEqual(self.c.get("/api/saved-routes/").data, [])

    def test_favourites(self):
        self.login(self.alice)
        r = self.c.post("/api/favourites/", {"node_id": self.n("SAC 101"), "label": "Lab"}, format="json")
        self.assertEqual(r.status_code, 201)
        dup = self.c.post("/api/favourites/", {"node_id": self.n("SAC 101")}, format="json")
        self.assertEqual(dup.status_code, 400)
        self.assertEqual(self.c.delete(f"/api/favourites/{r.data['id']}/").status_code, 204)

    def test_reports_own_only_and_login_required(self):
        self.assertEqual(self.c.post("/api/reports/", {"lift_id": 1, "description": "x"}).status_code, 401)
        self.login(self.alice)
        lift = Lift.objects.first()
        r = self.c.post("/api/reports/", {"lift_id": lift.id, "description": "Not working"}, format="json")
        self.assertEqual((r.status_code, r.data["status"]), (201, "pending"))
        self.login(self.bob)
        self.assertEqual(self.c.get("/api/reports/").data, [])

    def test_user_can_delete_account(self):
        self.login(self.bob)
        self.assertEqual(self.c.delete("/api/auth/me/").status_code, 204)
        self.assertFalse(User.objects.filter(username="bob").exists())


class PatternEvidenceTests(Base):
    def test_route_trace_names_every_pattern(self):
        data = facade.plan_route(None, self.n("Central Plaza"), self.n("SAC 310"), {"avoid_stairs": True},
                                 include_trace=True)
        used = {t["pattern"] for t in data["trace"]}
        self.assertEqual(used, {"Singleton", "Factory", "Builder", "Decorator", "Adapter", "Facade", "Proxy"})

    def test_app_api_does_not_expose_internals(self):
        r = APIClient().post("/api/routes/", {"start_node_id": self.n("Central Plaza"),
                                              "end_node_id": self.n("SAC 310")}, format="json")
        self.assertNotIn("trace", r.data)
        self.assertEqual(APIClient().get("/api/patterns/").status_code, 404)  # no pattern endpoint in the app

    def test_show_patterns_command(self):
        from io import StringIO
        out = StringIO()
        call_command("show_patterns", stdout=out)
        text = out.getvalue()
        for name in ["Singleton", "Factory", "Builder", "Decorator", "Adapter", "Facade", "Proxy"]:
            self.assertIn(name, text)
        self.assertIn("→ True", text)
        self.assertIn("blocked by the proxy", text)
        self.assertNotIn("Live check failed", text)

    def test_proxy_blocks_guest_resolve_over_api(self):
        o = Obstacle.objects.first()
        c = APIClient()
        self.assertEqual(c.post(f"/api/obstacles/{o.id}/resolve/").status_code, 403)
        c.force_authenticate(self.admin)
        self.assertEqual(c.post(f"/api/obstacles/{o.id}/resolve/").status_code, 200)
        o.refresh_from_db()
        self.assertEqual(o.status, "resolved")


class AccountFeatureTests(Base):
    def setUp(self):
        self.c = APIClient()

    def register(self, email="nadia@northsouth.edu", password="Str0ng-pass-2026", **extra):
        return self.c.post("/api/auth/register/", {"full_name": "Nadia Islam", "email": email,
                                                   "password": password, **extra}, format="json")

    def test_only_nsu_email_can_register(self):
        r = self.register(email="nadia@gmail.com")
        self.assertEqual(r.status_code, 400)
        self.assertIn("northsouth.edu", str(r.data["email"]))
        r = self.register(student_id="2112345642")
        self.assertEqual(r.status_code, 201)
        self.assertEqual((r.data["user"]["role"], r.data["user"]["full_name"]), ("student", "Nadia Islam"))
        self.assertEqual(self.register().status_code, 400)  # same email twice

    def test_weak_password_rejected(self):
        r = self.register(password="12345678")
        self.assertEqual(r.status_code, 400)
        self.assertIn("password", r.data)

    def test_sign_in_with_email_and_logout(self):
        self.register()
        r = self.c.post("/api/auth/login/", {"email": "NADIA@northsouth.edu", "password": "Str0ng-pass-2026"})
        self.assertEqual(r.status_code, 200)
        self.c.credentials(HTTP_AUTHORIZATION=f"Token {r.data['token']}")
        self.assertEqual(self.c.get("/api/auth/me/").data["email"], "nadia@northsouth.edu")
        self.c.post("/api/auth/logout/")
        self.assertEqual(self.c.get("/api/auth/me/").status_code, 401)
        bad = APIClient().post("/api/auth/login/", {"email": "nadia@northsouth.edu", "password": "wrong"})
        self.assertEqual(bad.status_code, 400)

    def test_forgot_password_flow(self):
        from django.core import mail
        self.register()
        r = self.c.post("/api/auth/password/reset/", {"email": "nadia@northsouth.edu"})
        self.assertEqual(len(mail.outbox), 1)
        link = mail.outbox[0].body.split("/reset-password/")[1].split()[0]
        uid, token = link.strip("/").split("/")
        self.assertEqual(self.c.post("/api/auth/password/reset/confirm/",
                                     {"uid": uid, "token": token, "new_password": "Brand-new-pass-77"}).status_code, 200)
        self.assertEqual(self.c.post("/api/auth/password/reset/confirm/",  # link works only once
                                     {"uid": uid, "token": token, "new_password": "Another-pass-88"}).status_code, 400)
        ok = self.c.post("/api/auth/login/", {"email": "nadia@northsouth.edu", "password": "Brand-new-pass-77"})
        self.assertEqual(ok.status_code, 200)
        unknown = self.c.post("/api/auth/password/reset/", {"email": "nobody@northsouth.edu"})
        self.assertEqual(unknown.data["detail"], r.data["detail"])  # same answer: no account enumeration

    def test_change_password_and_profile_photo(self):
        import io
        from PIL import Image
        from django.core.files.uploadedfile import SimpleUploadedFile
        t = self.register().data["token"]
        self.c.credentials(HTTP_AUTHORIZATION=f"Token {t}")
        self.assertEqual(self.c.post("/api/auth/password/change/", {"current_password": "nope",
                                                                     "new_password": "Xx-new-pass-2026"}).status_code, 400)
        r = self.c.post("/api/auth/password/change/", {"current_password": "Str0ng-pass-2026",
                                                        "new_password": "Xx-new-pass-2026"})
        self.c.credentials(HTTP_AUTHORIZATION=f"Token {r.data['token']}")
        buf = io.BytesIO(); Image.new("RGB", (40, 40), "navy").save(buf, "PNG")
        r = self.c.patch("/api/auth/me/", {"avatar": SimpleUploadedFile("me.png", buf.getvalue(), "image/png"),
                                           "full_name": "Nadia I."}, format="multipart")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertTrue(r.data["avatar_url"].endswith(".png"))
        self.assertEqual(r.data["full_name"], "Nadia I.")
        bad = self.c.patch("/api/auth/me/", {"avatar": SimpleUploadedFile("x.png", b"not an image", "image/png")},
                           format="multipart")
        self.assertEqual(bad.status_code, 400)


class AdminDashboardApiTests(Base):
    def test_students_are_kept_out(self):
        c = APIClient(); c.force_authenticate(self.alice)
        for url in ["/api/admin/stats/", "/api/admin/reports/", "/api/admin/obstacles/", "/api/admin/users/"]:
            self.assertEqual(c.get(url).status_code, 403, url)

    def test_admin_reviews_reports_and_manages_closures(self):
        c = APIClient(); c.force_authenticate(self.admin)
        before = c.get("/api/admin/stats/").data["reports"]["pending"]
        report = facade.submit_report(self.alice, "Door jammed", path_id=Path.objects.filter(path_type="door").first().id)
        self.assertEqual(c.get("/api/admin/stats/").data["reports"]["pending"], before + 1)
        r = c.post(f"/api/admin/reports/{report.id}/verify/", {"merge": True}, format="json")
        self.assertEqual(r.data["status"], "verified")
        self.assertEqual(c.post(f"/api/admin/reports/{report.id}/reject/").status_code, 400)  # already reviewed
        lift = Lift.objects.get(name="SAC Lift A")
        r = c.post("/api/admin/obstacles/", {"lift_id": lift.id, "obstacle_type": "lift_out_of_order",
                                             "description": "Maintenance"}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(c.post(f"/api/obstacles/{r.data['id']}/resolve/").status_code, 200)
        self.assertTrue(c.get("/api/admin/obstacles/").data["resolved"])

    def test_admin_changes_roles_but_not_own(self):
        c = APIClient(); c.force_authenticate(self.admin)
        self.assertEqual(c.post(f"/api/admin/users/{self.alice.id}/", {"role": "admin"}, format="json").status_code, 200)
        self.alice.refresh_from_db(); self.assertTrue(self.alice.is_staff)
        self.assertEqual(c.post(f"/api/admin/users/{self.admin.id}/", {"role": "student"}, format="json").status_code, 400)


class NsuPilotMapTests(TestCase):
    """The real NSU pilot map (seed_pilot) loads and routes sensibly."""

    @classmethod
    def setUpTestData(cls):
        call_command("seed_legacy_pilot", verbosity=0)

    def route(self, start, end, **needs):
        n = lambda name: Node.objects.get(name=name).id  # noqa: E731
        return facade.plan_route(None, n(start), n(end), needs)

    def test_maps_and_bridge(self):
        self.assertEqual(sorted(MapLayer.objects.filter(building__code="SAC").values_list("level_number", flat=True)),
                         [1, 2, 3, 4, 5])
        self.assertTrue(Path.objects.filter(from_node__name="SAC bridge door (level 5)",
                                            to_node__name="NAC bridge door (level 5)").exists())

    def test_step_free_to_medical_center_uses_working_lift(self):
        r = self.route("Main gate", "Medical Center", avoid_stairs=True)
        self.assertTrue(r["found"])
        types = [s["path_type"] for seg in r["segments"] for s in seg["steps"]]
        self.assertIn("lift", types)
        self.assertNotIn("stairs", types)
        self.assertIn("Take SAC Lift 1 to SAC Level 4.", [d for seg in r["segments"] for d in seg["directions"]])
        self.assertGreater(r["unverified_paths"], 0)  # honest: not surveyed yet

    def test_sac_to_nac_on_level_5_uses_bridge(self):
        r = self.route("SAC 501", "NAC 502", avoid_stairs=True)
        layers = [seg["layer"]["name"] for seg in r["segments"]]
        self.assertEqual(layers, ["SAC Level 5", "NAC Level 5"])

    def test_verified_wheelchair_waits_for_survey(self):
        self.assertFalse(self.route("Main gate", "Medical Center", requires_wheelchair_access=True)["found"])

    def test_known_facilities_are_searchable(self):
        names = {n.name for n in facade.search_locations("Lounge")}
        self.assertEqual(names, {"Boys' Lounge", "Girls' Lounge"})


class ReactAppServedByDjangoTests(Base):
    def test_react_pages_and_assets(self):
        for url in ["/", "/closures", "/account"]:
            r = self.client.get(url)
            self.assertEqual(r.status_code, 200, url)
            self.assertIn(b'<div id="root">', b"".join(r.streaming_content))
        self.assertEqual(self.client.get("/api/obstacles/").status_code, 200)  # API not swallowed


class AdminPanelTests(Base):
    def test_admin_pages_and_actions(self):
        self.client.force_login(self.admin)
        for url in ["/admin/campus/obstacle/", "/admin/campus/obstacle/add/", "/admin/accounts/obstaclereport/",
                    "/admin/campus/path/", "/admin/campus/node/"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)
        r = facade.submit_report(self.alice, "Door jammed", path_id=Path.objects.filter(path_type="door").first().id)
        self.client.post("/admin/accounts/obstaclereport/",
                         {"action": "verify_selected", "_selected_action": [r.id]})
        r.refresh_from_db()
        self.assertEqual(r.status, "verified")
        o = r.obstacle
        self.client.post("/admin/campus/obstacle/", {"action": "resolve_selected", "_selected_action": [o.id]})
        o.refresh_from_db()
        self.assertEqual((o.status, o.resolved_by), ("resolved", self.admin))

    def test_admin_create_obstacle_goes_through_service(self):
        self.client.force_login(self.admin)
        lift = Lift.objects.get(name="SAC Lift A")
        r = self.client.post("/admin/campus/obstacle/add/", {
            "lift": lift.id, "obstacle_type": "lift_out_of_order", "description": "maintenance",
            "start_time_0": "2026-01-01", "start_time_1": "08:00:00", "end_time_kind": "estimated"})
        self.assertEqual(r.status_code, 302, getattr(r, "context", None) and r.context["adminform"].form.errors)
        o = Obstacle.objects.get(lift=lift)
        self.assertEqual(o.created_by, self.admin)
