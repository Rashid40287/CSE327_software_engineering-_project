"""
python manage.py seed_demo [--reset]

FICTIONAL test campus used by the automated tests (not North South University).
The real NSU pilot map is loaded by  python manage.py seed_pilot.

A campus overview and two buildings (3 + 2 floors) that deliberately include
every case the routing rules must handle:
  * stairs vs lifts between floors
  * a gentle ramp (6%), a steep ramp (10%) and a ramp with UNKNOWN slope
  * a lift with an active "out of order" obstacle (SAC Lift B)
  * paths with and without surveyed width / verification (NAC is not surveyed yet)

All x/y coordinates use the plans' 1000 x 600 drawing grid; indoor distances
are taken from the drawing (20 units = 1 metre).
"""

import math

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand
from django.db import transaction

from campus.floorplans import campus_plan, floor_plan
from campus.models import Building, Lift, MapLayer, Node, Obstacle, Path

UNITS_PER_METRE = 20
CORRIDOR_Y = 310


class Command(BaseCommand):
    help = "Load the fictional test campus used by the automated tests"

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Delete existing map data first")

    @transaction.atomic
    def handle(self, *args, reset=False, **opts):
        if reset:
            from accounts.models import ObstacleReport
            ObstacleReport.objects.all().delete()
            Obstacle.objects.all().delete()
            Building.objects.all().delete()
            MapLayer.objects.all().delete()
        if Building.objects.exists():
            self.stdout.write(self.style.WARNING("Data already present; use --reset to reload."))
            return

        User = get_user_model()
        admin, created = User.objects.get_or_create(
            username="admin", defaults={"is_staff": True, "is_superuser": True, "email": "admin@northsouth.edu"}
        )
        if created:
            admin.set_password("admin12345")  # development only
            admin.save()
        from accounts.models import UserProfile
        UserProfile.objects.get_or_create(user=admin, defaults={"full_name": "Facility Admin"})

        n = {}  # node lookup by key

        def node(key, layer, name, ntype, x, y, searchable=False):
            n[key] = Node.objects.create(map_layer=layer, name=name, node_type=ntype, x=x, y=y,
                                         is_searchable=searchable)
            return n[key]

        def path(a, b, ptype, dist=None, slope=None, width=None, verified=False, lift=None, bidir=True):
            if dist is None:  # same-floor path: measure it on the drawing
                dist = round(math.dist((float(n[a].x), float(n[a].y)), (float(n[b].x), float(n[b].y)))
                             / UNITS_PER_METRE, 1)
            return Path.objects.create(from_node=n[a], to_node=n[b], path_type=ptype, distance_m=dist,
                                       slope_percent=slope, clear_width_mm=width,
                                       accessibility_verified=verified, lift=lift, is_bidirectional=bidir)

        def save_svg(layer, filename, svg):
            filename = f"demo_{filename}"
            if default_storage.exists(f"maps/{filename}"):
                default_storage.delete(f"maps/{filename}")  # keep the same file name on --reset
            layer.svg_file.save(filename, ContentFile(svg.encode()), save=True)

        def build_floor(code, bname, lvl, *, lift_b, entrance, side_entrance, rooms, verified, corridor_w):
            layer = MapLayer.objects.create(building=Building.objects.get(code=code), layer_type="floor",
                                            level_number=lvl, name=f"{code} Floor {lvl}")
            save_svg(layer, f"{code.lower()}_floor_{lvl}.svg",
                     floor_plan(code, bname, lvl, rooms, lift_b=lift_b, entrance=entrance,
                                side_entrance=side_entrance))
            p = f"{code.lower()}{lvl}"
            node(f"{p}_la", layer, f"{code} {lvl} Lift A" if code == "SAC" else f"{code} {lvl} lift",
                 "lift_stop", 140, CORRIDOR_Y)
            if lift_b:
                node(f"{p}_lb", layer, f"{code} {lvl} Lift B", "lift_stop", 240, CORRIDOR_Y)
            node(f"{p}_j", layer, f"{code} {lvl} corridor junction", "junction", 490, CORRIDOR_Y)
            node(f"{p}_st", layer, f"{code} {lvl} stair landing", "stair_landing", 620, CORRIDOR_Y)
            node(f"{p}_e", layer, f"{code} {lvl} east corridor", "junction", 800, CORRIDOR_Y)
            node(f"{p}_w", layer, f"{code} {lvl} west corridor", "junction", 340, CORRIDOR_Y)
            # corridor spine, west to east
            spine = [f"{p}_la"] + ([f"{p}_lb"] if lift_b else []) + [f"{p}_w", f"{p}_j", f"{p}_st", f"{p}_e"]
            w = corridor_w
            for a, b in zip(spine, spine[1:]):
                path(a, b, "corridor", width=w, verified=verified)
            # rooms (searchable), each joined to the corridor point in front of its door
            room_w = 1600 if verified else None
            node(f"{p}_room", layer, rooms["main"], "room", 800, 250, True)
            path(f"{p}_e", f"{p}_room", "corridor", width=room_w, verified=verified)
            node(f"{p}_wc", layer, rooms["wc"], "room", 755, 370, True)
            path(f"{p}_e", f"{p}_wc", "door", width=950 if verified else None, verified=verified)
            for (x0, x1, label), joint in zip(rooms["north"], (f"{p}_w", f"{p}_st")):
                key = f"{p}_{label.split()[-1]}"
                node(key, layer, label, "room", (x0 + x1) / 2, 250, True)
                path(joint, key, "corridor", width=room_w, verified=verified)
            node(f"{p}_sw", layer, rooms["south_wide"], "room", 240, 370, True)
            path(f"{p}_w", f"{p}_sw", "door", width=room_w, verified=verified)
            return layer

        # ---------- campus overview ----------
        campus = MapLayer.objects.create(layer_type="campus", name="Campus overview")
        save_svg(campus, "campus_overview.svg", campus_plan())
        node("plaza", campus, "Central Plaza", "outdoor", 500, 300, True)
        node("sac_front", campus, "SAC front", "outdoor", 215, 270)
        node("nac_front", campus, "NAC front", "outdoor", 785, 300)
        node("gate", campus, "Main gate", "outdoor", 500, 545, True)
        path("plaza", "sac_front", "outdoor", 60, width=3000, verified=True)
        path("plaza", "nac_front", "outdoor", 55, width=3000, verified=True)
        path("gate", "plaza", "outdoor", 45, width=4000, verified=True)

        # ---------- SAC: 3 floors, surveyed; Lift A (all floors), Lift B (floors 1-2) ----------
        sac = Building.objects.create(name="South Academic Building", code="SAC")
        lift_a = Lift.objects.create(building=sac, name="SAC Lift A")
        lift_b = Lift.objects.create(building=sac, name="SAC Lift B")
        main_room = {1: "SAC 101", 2: "SAC 205", 3: "SAC 310"}
        for lvl in (1, 2, 3):
            rooms = {"north": [(300, 480, f"SAC {lvl}02"), (500, 680, f"SAC {lvl}03")],
                     "main": main_room[lvl], "wc": f"SAC {lvl} accessible toilet",
                     "south_room": f"SAC {lvl}06", "south_extra": f"SAC {lvl}05",
                     "south_wide": f"SAC {lvl}04"}
            build_floor("SAC", "South Academic Building", lvl, lift_b=lvl <= 2,
                        entrance="ramp" if lvl == 1 else None, side_entrance=False,
                        rooms=rooms, verified=True, corridor_w=1800)
        sac1 = MapLayer.objects.get(name="SAC Floor 1")
        node("sac1_entr", sac1, "SAC main entrance", "entrance", 490, 520, True)
        path("sac_front", "sac1_entr", "ramp", 12, slope=6.0, width=1500, verified=True)
        path("sac1_entr", "sac1_j", "door", width=1100, verified=True)
        for lo, hi in ((1, 2), (2, 3)):
            path(f"sac{lo}_la", f"sac{hi}_la", "lift", 4, width=1100, verified=True, lift=lift_a)
            path(f"sac{lo}_st", f"sac{hi}_st", "stairs", 9)
        path("sac1_lb", "sac2_lb", "lift", 4, width=1000, verified=True, lift=lift_b)

        # ---------- NAC: 2 floors, NOT surveyed yet (no verified flags, some widths missing) ----------
        nac = Building.objects.create(name="North Academic Building", code="NAC")
        lift_n = Lift.objects.create(building=nac, name="NAC Lift")
        for lvl in (1, 2):
            rooms = {"north": [(300, 480, f"NAC {lvl}02"), (500, 680, f"NAC {lvl}03")],
                     "main": f"NAC {lvl}10", "wc": f"NAC {lvl} accessible toilet",
                     "south_room": f"NAC {lvl}06", "south_extra": f"NAC {lvl}05",
                     "south_wide": f"NAC {lvl}04"}
            build_floor("NAC", "North Academic Building", lvl, lift_b=False,
                        entrance="steps" if lvl == 1 else None, side_entrance=lvl == 1,
                        rooms=rooms, verified=False, corridor_w=1700)
        nac1 = MapLayer.objects.get(name="NAC Floor 1")
        node("nac1_main", nac1, "NAC main entrance (steps)", "entrance", 490, 520, True)
        node("nac1_side", nac1, "NAC side entrance", "entrance", 60, 420)
        path("nac_front", "nac1_main", "stairs", 5)                                # 4 steps
        path("nac_front", "nac1_main", "ramp", 15, slope=10.0, width=1200)         # steep ramp
        path("nac_front", "nac1_side", "ramp", 25, slope=None, width=1300)         # slope not surveyed
        path("nac1_main", "nac1_j", "door", width=1000)
        path("nac1_side", "nac1_la", "door", width=950)
        path("nac1_la", "nac2_la", "lift", 4, width=1000, lift=lift_n)
        path("nac1_st", "nac2_st", "stairs", 9)

        # ---------- an administrator-confirmed obstacle ----------
        Obstacle.objects.create(lift=lift_b, obstacle_type="lift_out_of_order",
                                description="Door sensor fault; engineer booked.", created_by=admin)

        # ---------- a demo student, so every user table has an example row ----------
        from accounts.models import FavouritePlace, MobilityProfile, ObstacleReport, SavedRoute
        student, created = User.objects.get_or_create(username="student", defaults={"email": "student@northsouth.edu"})
        if created:
            student.set_password("student12345")  # development only
            student.save()
        MobilityProfile.objects.update_or_create(user=student, defaults={"avoid_stairs": True, "avoid_steep_ramps": True})
        FavouritePlace.objects.get_or_create(user=student, node=n["sac2_room"], defaults={"label": "My lecture room"})
        SavedRoute.objects.get_or_create(user=student, start_node=n["gate"], end_node=n["sac3_room"],
                                         defaults={"label": "Gate to SAC 310"})
        ObstacleReport.objects.get_or_create(
            reporter=student, path=Path.objects.get(from_node=n["nac1_side"], to_node=n["nac1_la"]),
            defaults={"description": "Side door to the NAC lift is locked after 5 pm."})

        self.stdout.write(self.style.SUCCESS(
            f"Demo (test) data loaded: {Building.objects.count()} buildings, {MapLayer.objects.count()} layers, "
            f"{Node.objects.count()} nodes, {Path.objects.count()} paths, {Obstacle.objects.count()} obstacle(s)."
        ))
