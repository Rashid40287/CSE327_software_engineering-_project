"""
python manage.py show_database [--rows 5] [--table campus_path]

Prints the AccessPath database: every project table with its columns,
keys, constraints, row count and the first few rows. Works with SQLite and
PostgreSQL. The tables match the ER diagrams in the proposal (Figures 2 and 3).
"""

from django.apps import apps
from django.core.management.base import BaseCommand
from django.db import connection

# ER diagram order: map data (part A), then user data (part B)
MODELS = [
    ("campus", "Building"), ("campus", "MapLayer"), ("campus", "Node"), ("campus", "Lift"),
    ("campus", "Path"), ("campus", "Obstacle"),
    ("auth", "User"), ("accounts", "UserProfile"), ("accounts", "MobilityProfile"), ("accounts", "FavouritePlace"),
    ("accounts", "SavedRoute"), ("accounts", "ObstacleReport"),
]
HIDE = {"password"}  # never print password hashes


class Command(BaseCommand):
    help = "Show the AccessPath database tables, columns, constraints and sample rows"

    def add_arguments(self, parser):
        parser.add_argument("--rows", type=int, default=5, help="sample rows per table (default 5)")
        parser.add_argument("--table", help="show one table only, e.g. campus_path")
        parser.add_argument("--user", help="show everything stored for one account, e.g. --user you@northsouth.edu")

    def handle(self, *args, rows, table, user=None, **opts):
        bar = "=" * 100
        if user:
            return self.show_user(user, bar)
        self.stdout.write(self.style.MIGRATE_HEADING(
            f"{bar}\n AccessPath database ({connection.vendor}: {connection.settings_dict['NAME']})\n{bar}"))
        summary = []
        for app_label, name in MODELS:
            model = apps.get_model(app_label, name)
            meta = model._meta
            if table and meta.db_table != table:
                continue
            count = model.objects.count()
            summary.append((meta.db_table, count))
            self.stdout.write("")
            self.stdout.write(self.style.SUCCESS(f"TABLE {meta.db_table}  ({count} rows)  ← model {name}"))

            for f in meta.concrete_fields:
                kind = f.get_internal_type()
                notes = []
                if f.primary_key:
                    notes.append("PRIMARY KEY")
                if f.is_relation:
                    notes.append(f"FK → {f.related_model._meta.db_table}.id")
                if getattr(f, "unique", False) and not f.primary_key:
                    notes.append("UNIQUE")
                if f.null:
                    notes.append("nullable")
                if f.choices:
                    notes.append("one of: " + ", ".join(str(c[0]) for c in f.choices))
                self.stdout.write(f"   {f.column:<26} {kind:<22} {'; '.join(notes)}")

            for c in meta.constraints:
                self.stdout.write(self.style.WARNING(f"   CONSTRAINT {c.name}"))

            if rows and count:
                cols = [f for f in meta.concrete_fields if f.name not in HIDE][:8]
                data = [["-" if getattr(o, f.attname) is None else str(getattr(o, f.attname))
                         for f in cols] for o in model.objects.order_by("-pk")[:rows]]
                widths = [min(16, max(len(f.column), *(len(r[i]) for r in data))) for i, f in enumerate(cols)]
                line = lambda vals: "   " + " | ".join(v[:w].ljust(w) for v, w in zip(vals, widths))  # noqa: E731
                self.stdout.write(line([f.column for f in cols]))
                self.stdout.write("   " + "-+-".join("-" * w for w in widths))
                for r in data:
                    self.stdout.write(line(r))
                if count > rows:
                    self.stdout.write(f"   … {count - rows} older rows (newest shown first)")

        if not table:
            self.stdout.write("")
            self.stdout.write(self.style.MIGRATE_HEADING(f"{bar}\n Summary\n{bar}"))
            for t, c in summary:
                self.stdout.write(f"   {t:<32} {c:>5} rows")
            self.stdout.write("\n   Passwords are stored as hashes and are not shown.")

    def show_user(self, email, bar):
        from django.contrib.auth import get_user_model
        from django.utils.timezone import localtime
        U = get_user_model()
        u = U.objects.filter(email__iexact=email).first() or U.objects.filter(username__iexact=email).first()
        self.stdout.write(self.style.MIGRATE_HEADING(
            f"{bar}\n Account stored in the database ({connection.vendor}: {connection.settings_dict['NAME']})\n{bar}"))
        if not u:
            self.stdout.write(self.style.ERROR(f"   No account with email {email}"))
            return

        def block(title, obj, fields):
            self.stdout.write("")
            self.stdout.write(self.style.SUCCESS(f"TABLE {title}"))
            if obj is None:
                self.stdout.write("   (no row)")
                return
            for label, value in fields:
                self.stdout.write(f"   {label:<22} {'-' if value in (None, '') else value}")

        algo = u.password.split("$", 1)[0] if u.password else "none"
        block("auth_user", u, [
            ("id", u.pk), ("username", u.username), ("email", u.email),
            ("password", f"[hashed with {algo}, original password is not stored]"),
            ("is_staff (admin)", u.is_staff), ("is_active", u.is_active),
            ("date_joined", localtime(u.date_joined).strftime("%Y-%m-%d %H:%M:%S (Dhaka time)")),
            ("last_login", localtime(u.last_login).strftime("%Y-%m-%d %H:%M:%S (Dhaka time)") if u.last_login else None),
        ])
        p = getattr(u, "profile", None)
        block("accounts_userprofile", p, p and [
            ("id", p.pk), ("user_id", f"{p.user_id}  (FK -> auth_user.id)"), ("full_name", p.full_name),
            ("student_id", p.student_id), ("avatar", p.avatar.name if p.avatar else None),
        ])
        from accounts.models import FavouritePlace, MobilityProfile, ObstacleReport, SavedRoute
        m = MobilityProfile.objects.filter(user=u).first()
        if m:
            fields = [("id", m.pk), ("user_id", f"{m.user_id}  (FK -> auth_user.id)")]
            fields += [(f.name, getattr(m, f.attname)) for f in m._meta.concrete_fields
                       if f.name not in ("id", "user")]
        block("accounts_mobilityprofile", m, m and fields)
        try:
            from rest_framework.authtoken.models import Token
            tokens = Token.objects.filter(user=u).count()
        except Exception:
            tokens = 0
        self.stdout.write("")
        self.stdout.write(self.style.SUCCESS("Related rows"))
        for label, n in [("accounts_favouriteplace", FavouritePlace.objects.filter(user=u).count()),
                         ("accounts_savedroute", SavedRoute.objects.filter(user=u).count()),
                         ("accounts_obstaclereport", ObstacleReport.objects.filter(reporter=u).count()),
                         ("authtoken_token (signed-in sessions)", tokens)]:
            self.stdout.write(f"   {label:<38} {n} rows")
