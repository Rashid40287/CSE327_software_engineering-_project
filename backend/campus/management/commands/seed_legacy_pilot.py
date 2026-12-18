"""
python manage.py seed_pilot [--reset]

Loads the AccessPath pilot map of NORTH SOUTH UNIVERSITY (Plot 15, Block B,
Bashundhara R/A, Dhaka 1229): the campus overview plus the South Academic
Building (SAC) and North Academic Building (NAC), levels 1 to 5, joined by the
level-5 bridge.

Real (public sources / project team): building names and positions, storeys,
the level-5 SAC–NAC bridge, Medical Center (SAC L4), Boys' lounge (SAC L1),
Girls' lounge (NAC L1).
Placeholders until the survey: room positions and numbers, lift/stair positions,
distances, widths, slopes, entrance accessibility. Every path is therefore
saved with accessibility_verified = False and no width, so the "verified
wheelchair" mode only works after the survey has been entered (see MAP_GUIDE.md).

The fictional test campus used by the automated tests is  seed_demo.
"""

import math

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand
from django.db import transaction

from campus import nsu_plans
from campus.models import Building, Lift, MapLayer, Node, Obstacle, Path

INDOOR_UNITS_PER_M = 11.5   # schematic floor plans: about 80 m building length
CAMPUS_UNITS_PER_M = 5.5    # schematic campus: about 180 m across
CORRIDOR_Y = 310
LEVELS = range(1, 6)

# corridor points along each floor, west to east: key -> (x, node type)
SPINE = [("stW", 120, "stair_landing"), ("c150", 150, "junction"), ("c310", 310, "junction"),
         ("l1", 465, "lift_stop"), ("l2", 545, "lift_stop"), ("c590", 590, "junction"),
         ("c690", 690, "junction"), ("c740", 740, "junction"), ("c855", 855, "junction"),
         ("stE", 880, "stair_landing")]
# rooms: key -> (x, y, corridor point it opens onto)
ROOMS = {"n1": (150, 250, "c150"), "n2": (330, 250, "c310"), "n3": (680, 250, "c690"),
         "n4": (855, 250, "c855"), "s1": (295, 370, "c310"), "s2": (590, 370, "c590"),
         "s3": (735, 370, "c740")}
SPECIAL = {("SAC", 1, "s1"): "Boys' Lounge", ("SAC", 4, "n3"): "Medical Center",
           ("NAC", 1, "s1"): "Girls' Lounge"}


class Command(BaseCommand):
    help = "Load the North South University pilot map (SAC + NAC, levels 1-5)"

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
            self.stdout.write(self.style.WARNING("Map data already present; use --reset to reload."))
            return

        User = get_user_model()
        admin, created = User.objects.get_or_create(
            username="admin", defaults={"is_staff": True, "is_superuser": True, "email": "admin@northsouth.edu"})
        if created:
            admin.set_password("admin12345")  # development only
            admin.save()
        from accounts.models import UserProfile
        UserProfile.objects.get_or_create(user=admin, defaults={"full_name": "Facility Admin"})

        n = {}

        def node(key, layer, name, ntype, x, y, searchable=False):
            n[key] = Node.objects.create(map_layer=layer, name=name, node_type=ntype, x=x, y=y,
                                         is_searchable=searchable)

        def measured(a, b, scale):
            return round(math.dist((float(n[a].x), float(n[a].y)), (float(n[b].x), float(n[b].y))) / scale, 1)

        def path(a, b, ptype, dist, lift=None):
            # Not surveyed yet: no width, no slope, not verified (see module docstring)
            return Path.objects.create(from_node=n[a], to_node=n[b], path_type=ptype, distance_m=dist,
                                       lift=lift, accessibility_verified=False)

        def save_svg(layer, filename, svg):
            if default_storage.exists(f"maps/{filename}"):
                default_storage.delete(f"maps/{filename}")
            layer.svg_file.save(filename, ContentFile(svg.encode()), save=True)

        # ---------------- campus overview ----------------
        campus = MapLayer.objects.create(layer_type="campus", name="NSU campus")
        save_svg(campus, "nsu_campus.svg", nsu_plans.campus_overview())
        for key, name, ntype, x, y, s in [
            ("gate", "Main gate", "outdoor", 50, 300, True),
            ("plaza", "Entrance plaza", "outdoor", 140, 300, False),
            ("admin", "Admin Building entrance", "entrance", 232, 300, True),
            ("walk_n", "North walkway", "outdoor", 250, 160, False),
            ("walk_s", "South walkway", "outdoor", 250, 440, False),
            ("court", "Central courtyard", "outdoor", 600, 340, True),
            ("nac_out", "NAC front", "outdoor", 560, 222, False),
            ("sac_out", "SAC front", "outdoor", 560, 378, False),
            ("library", "Library entrance", "entrance", 845, 395, True),
        ]:
            node(key, campus, name, ntype, x, y, s)
        for a, b in [("gate", "plaza"), ("plaza", "admin"), ("plaza", "walk_n"), ("plaza", "walk_s"),
                     ("walk_n", "court"), ("walk_s", "court"), ("court", "nac_out"), ("court", "sac_out"),
                     ("walk_n", "nac_out"), ("walk_s", "sac_out"),
                     ("court", "library")]:
            path(a, b, "outdoor", measured(a, b, CAMPUS_UNITS_PER_M))

        # ---------------- SAC and NAC, levels 1-5 ----------------
        for code, bname, bridge_side in (("SAC", "South Academic Building", "north"),
                                         ("NAC", "North Academic Building", "south")):
            bld = Building.objects.create(code=code, name=bname,
                                          description="10 storeys. Pilot covers levels 1-5.")
            lifts = [Lift.objects.create(building=bld, name=f"{code} Lift {i}") for i in (1, 2)]
            for lvl in LEVELS:
                p = f"{code.lower()}{lvl}"
                names = {k: SPECIAL.get((code, lvl, k), f"{code} {lvl}0{i}")
                         for i, k in enumerate(["n1", "n2", "n3", "n4", "s1", "s2", "s3"], start=1)}
                layer = MapLayer.objects.create(building=bld, layer_type="floor", level_number=lvl,
                                                name=f"{code} Level {lvl}")
                has_bridge = lvl == 5
                save_svg(layer, f"nsu_{code.lower()}_level_{lvl}.svg", nsu_plans.floor_plan(
                    code, bname, lvl, names, entrance=lvl == 1, bridge_side=bridge_side if has_bridge else None))

                # corridor spine
                for key, x, ntype in SPINE:
                    label = {"stW": "west stairs", "stE": "east stairs", "l1": "Lift 1", "l2": "Lift 2"}.get(key)
                    node(f"{p}_{key}", layer, f"{code} {lvl} {label}" if label else f"{code} {lvl} corridor",
                         ntype, x, CORRIDOR_Y)
                for (a, _, _), (b, _, _) in zip(SPINE, SPINE[1:]):
                    path(f"{p}_{a}", f"{p}_{b}", "corridor", measured(f"{p}_{a}", f"{p}_{b}", INDOOR_UNITS_PER_M))

                # rooms (skip the ones replaced by the entrance or the bridge)
                skip = set()
                if lvl == 1:
                    skip.add("s2")
                if has_bridge:
                    skip |= {"n3", "n4"} if bridge_side == "north" else {"s3"}
                for k, (x, y, joint) in ROOMS.items():
                    if k in skip:
                        continue
                    node(f"{p}_{k}", layer, names[k], "room", x, y, True)
                    path(f"{p}_{joint}", f"{p}_{k}", "door", measured(f"{p}_{joint}", f"{p}_{k}", INDOOR_UNITS_PER_M))
                node(f"{p}_wc", layer, f"{code} {lvl} washroom", "room", 465, 370, True)
                path(f"{p}_l1", f"{p}_wc", "door", measured(f"{p}_l1", f"{p}_wc", INDOOR_UNITS_PER_M))

                if lvl == 1:
                    node(f"{p}_entr", layer, f"{code} main entrance", "entrance", 590, 520, True)
                    path(f"{p}_c590", f"{p}_entr", "corridor", measured(f"{p}_c590", f"{p}_entr", INDOOR_UNITS_PER_M))
                if has_bridge:
                    bx, by = (765, 105) if bridge_side == "north" else (735, 520)
                    node(f"{p}_bridge", layer, f"{code} bridge door (level 5)", "junction", bx, by)
                    path(f"{p}_c740", f"{p}_bridge", "corridor", measured(f"{p}_c740", f"{p}_bridge", INDOOR_UNITS_PER_M))

            # between levels: two lifts and two staircases
            for lo, hi in zip(LEVELS, list(LEVELS)[1:]):
                a, b = f"{code.lower()}{lo}", f"{code.lower()}{hi}"
                path(f"{a}_l1", f"{b}_l1", "lift", 4, lift=lifts[0])
                path(f"{a}_l2", f"{b}_l2", "lift", 4, lift=lifts[1])
                path(f"{a}_stW", f"{b}_stW", "stairs", 8)
                path(f"{a}_stE", f"{b}_stE", "stairs", 8)
            # campus <-> level 1 (entrance access not surveyed: recorded as a door, unverified)
            path("nac_out" if code == "NAC" else "sac_out", f"{code.lower()}1_entr", "door", 6)

        # the level-5 bridge
        path("sac5_bridge", "nac5_bridge", "corridor", 30)

        # ---------------- demo closure + demo student for the presentation ----------------
        Obstacle.objects.create(
            lift=Lift.objects.get(name="SAC Lift 2"), obstacle_type="lift_out_of_order",
            description="Demo closure for the presentation. Resolve it in the admin panel.", created_by=admin)

        from accounts.models import FavouritePlace, MobilityProfile, ObstacleReport, SavedRoute
        student, created = User.objects.get_or_create(username="student", defaults={"email": "student@northsouth.edu"})
        if created:
            student.set_password("student12345")  # development only
            student.save()
        MobilityProfile.objects.update_or_create(user=student, defaults={"avoid_stairs": True})
        from accounts.models import UserProfile
        UserProfile.objects.get_or_create(user=student, defaults={"full_name": "Demo Student", "student_id": "2112345642"})
        # a second demo student and a few reports over the last days, so the admin dashboard has data
        from datetime import timedelta
        from django.utils import timezone
        rafi, created = User.objects.get_or_create(username="rafi", defaults={"email": "rafi.ahmed@northsouth.edu"})
        if created:
            rafi.set_password("student12345")
            rafi.save()
        UserProfile.objects.get_or_create(user=rafi, defaults={"full_name": "Rafi Ahmed", "student_id": "2031457042"})
        MobilityProfile.objects.get_or_create(user=rafi)
        for days, who, target, text in [
            (1, rafi, {"lift": Lift.objects.get(name="SAC Lift 1")}, "Demo report: Lift 1 stopped between levels 3 and 4."),
            (3, rafi, {"path": Path.objects.get(from_node=n["court"], to_node=n["sac_out"])}, "Demo report: puddle blocks the ramp side of the walkway."),
            (6, student, {"path": Path.objects.get(from_node=n["nac2_c310"], to_node=n["nac2_n2"])}, "Demo report: door to NAC 202 is stuck."),
        ]:
            r = ObstacleReport.objects.create(reporter=who, description=text, **target)
            ObstacleReport.objects.filter(pk=r.pk).update(created_at=timezone.now() - timedelta(days=days))
        FavouritePlace.objects.get_or_create(user=student, node=n["sac4_n3"], defaults={"label": "Medical Center"})
        SavedRoute.objects.get_or_create(user=student, start_node=n["gate"], end_node=n["nac5_n2"],
                                         defaults={"label": "Main gate to NAC 502"})
        ObstacleReport.objects.get_or_create(
            reporter=student, lift=Lift.objects.get(name="NAC Lift 1"),
            defaults={"description": "Demo report: the level 3 call button does not work."})

        self.stdout.write(self.style.SUCCESS(
            f"NSU pilot map loaded: {Building.objects.count()} buildings, {MapLayer.objects.count()} maps, "
            f"{Node.objects.count()} places, {Path.objects.count()} paths. All paths are marked 'not surveyed'."))
