"""
python manage.py show_patterns [--pattern NAME]

For the viva: prints every design pattern used in AccessPath with
what it does, why, when it runs, where the code is, and a live check
computed from the real code. Then it calculates one real route and shows,
step by step, which pattern did what.

Needs the map data (python manage.py seed_pilot) for the example route.
"""

import textwrap

from django.core.management.base import BaseCommand

from campus.models import Node
from campus.patterns import catalogue
from campus.services.facade import facade


class Command(BaseCommand):
    help = "Explain the design patterns used in AccessPath, with live evidence"

    def add_arguments(self, parser):
        parser.add_argument("--pattern", help="Show only this pattern, e.g. --pattern Proxy")

    def wrap(self, label, text, width=96):
        lines = textwrap.wrap(text, width=width - 18) or [""]
        self.stdout.write(f"  {label:<15} {lines[0]}")
        for line in lines[1:]:
            self.stdout.write(f"  {'':<15} {line}")

    def handle(self, *args, pattern=None, **opts):
        entries = catalogue()
        if pattern:
            entries = [e for e in entries if e["name"].lower() == pattern.lower()]
            if not entries:
                self.stderr.write("Unknown pattern. Choose one of: Singleton, Factory, Builder, Decorator, "
                                  "Adapter, Facade, Proxy.")
                return

        bar = "=" * 96
        self.stdout.write(self.style.MIGRATE_HEADING(f"{bar}\n AccessPath – design patterns ({len(catalogue())} used; "
                                                     f"the course asks for 6)\n{bar}"))
        for e in entries:
            self.stdout.write("")
            self.stdout.write(self.style.SUCCESS(f"{e['number']}. {e['name']}  ({e['kind']})"))
            self.wrap("What it does:", e["what"])
            self.wrap("Why:", e["why"])
            self.wrap("When it runs:", e["when"])
            self.wrap("Class:", e["class_name"])
            self.wrap("File:", e["file"])
            for i, u in enumerate(e["used_by"]):
                self.wrap("Used from:" if i == 0 else "", u)
            self.stdout.write(self.style.WARNING(f"  {'Live check:':<15} ") + e["live"])

        if pattern:
            return
        self.stdout.write("")
        pick = lambda names: Node.objects.filter(name__in=names).order_by("id").first()  # noqa: E731
        start = Node.objects.filter(external_id="F1-INFO-DESK").first() or pick(["Main gate", "Central Plaza"])
        end = Node.objects.filter(external_id="F3-NAC-311").first() or Node.objects.filter(name="Medical Center").first() or pick(["SAC 310"])
        if not (start and end):
            self.stdout.write("  Load the map first: python manage.py seed_pilot")
            return
        self.stdout.write(self.style.MIGRATE_HEADING(
            f"{bar}\n One real request: step-free route from {start.name} to {end.name}\n{bar}"))
        start, end = start.id, end.id
        data = facade.plan_route(None, start, end, {"avoid_stairs": True}, include_trace=True)
        for i, t in enumerate(data["trace"], 1):
            self.stdout.write(self.style.SUCCESS(f"  {i}. {t['pattern']:<10}") + f" {t['where']}")
            self.wrap("", t["what"])
        self.stdout.write("")
        metric = f"{data['routing_cost']} map cost units (not metres)" if data["total_distance_m"] is None else f"{data['total_distance_m']} m"
        self.stdout.write(f"  Result: {data['mode']} route, {metric}, "
                          f"{len(data['segments'])} maps.")
        self.stdout.write("  Tip: in VS Code press Ctrl+Shift+F and search  [PATTERN:  to see every place in the code.")
