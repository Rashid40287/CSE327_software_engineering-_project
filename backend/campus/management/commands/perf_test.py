"""
python manage.py perf_test [--requests 40] [--users 5]

Performance requirement: at least 95 % of route requests complete within 2 s
on a test graph of 500 nodes and 1,000 paths with five concurrent users.

Creates a temporary test building (25 x 20 grid = 500 nodes, 1,000 paths),
runs route requests from N concurrent threads through the same Facade the API
uses (graph build + Dijkstra + adapter, network time NOT included), prints the
results, then deletes the test data. Record the machine specification with the result.
"""

import platform
import random
import statistics
import threading
import time

from django.core.management.base import BaseCommand
from django.db import connection, connections

from campus.models import Building, MapLayer, Node, Path
from campus.services.facade import facade

W, H = 25, 20  # 500 nodes


class Command(BaseCommand):
    help = "Route-request performance test (500 nodes, 1,000 paths, concurrent users)"

    def add_arguments(self, parser):
        parser.add_argument("--requests", type=int, default=40, help="requests per user")
        parser.add_argument("--users", type=int, default=5)

    def handle(self, *args, requests, users, **opts):
        Building.objects.filter(code="PERF").delete()
        building = Building.objects.create(code="PERF", name="Performance test building")
        layer = MapLayer.objects.create(building=building, layer_type="floor", level_number=1, name="PERF floor")
        Node.objects.bulk_create([
            Node(map_layer=layer, name=f"P{x}-{y}", node_type="junction", x=x * 20, y=y * 20)
            for y in range(H) for x in range(W)])
        ids = list(layer.nodes.order_by("id").values_list("id", flat=True))
        at = lambda x, y: ids[y * W + x]

        rnd = random.Random(327)
        types = ["corridor"] * 8 + ["ramp", "stairs"]
        paths = []
        for y in range(H):
            for x in range(W):
                if x + 1 < W:
                    paths.append((at(x, y), at(x + 1, y)))
                if y + 1 < H:
                    paths.append((at(x, y), at(x, y + 1)))
        while len(paths) < 1000:  # diagonals to reach exactly 1,000 paths
            x, y = rnd.randrange(W - 1), rnd.randrange(H - 1)
            paths.append((at(x, y), at(x + 1, y + 1)))
        Path.objects.bulk_create([
            Path(from_node_id=a, to_node_id=b, path_type=rnd.choice(types), distance_m=rnd.randint(5, 30),
                 slope_percent=rnd.choice([None, 5, 7, 10]), clear_width_mm=rnd.choice([None, 800, 1200]),
                 accessibility_verified=rnd.random() < .7)
            for a, b in paths])
        self.stdout.write(f"Test graph: {len(ids)} nodes, {len(paths)} paths (plus pilot data)")

        times, failures, lock = [], [], threading.Lock()

        def user(seed):
            r = random.Random(seed)
            try:
                for _ in range(requests):
                    s, e = r.sample(ids, 2)
                    needs = r.choice([{}, {"avoid_stairs": True}, {"avoid_stairs": True, "avoid_steep_ramps": True}])
                    t0 = time.perf_counter()
                    facade.plan_route(None, s, e, needs)
                    with lock:
                        times.append(time.perf_counter() - t0)
            except Exception as exc:  # noqa: BLE001
                failures.append(repr(exc))
            finally:
                connections.close_all()

        try:
            threads = [threading.Thread(target=user, args=(i,)) for i in range(users)]
            t0 = time.perf_counter()
            for t in threads:
                t.start()
            for t in threads:
                t.join()
            wall = time.perf_counter() - t0
        finally:
            Building.objects.filter(code="PERF").delete()

        if not times:
            self.stderr.write(f"No successful requests. Errors: {failures[:3]}")
            return
        times.sort()
        p95 = times[max(0, int(len(times) * .95) - 1)]
        under = sum(t <= 2 for t in times) / len(times) * 100
        self.stdout.write(
            f"\nMachine: {platform.platform()} | Python {platform.python_version()} | "
            f"DB: {connection.vendor}\n"
            f"Users: {users} concurrent, {len(times)} requests, {len(failures)} errors, wall time {wall:.1f} s\n"
            f"Median {statistics.median(times)*1000:.0f} ms | p95 {p95*1000:.0f} ms | max {times[-1]*1000:.0f} ms\n"
            f"Requests within 2 s: {under:.1f} %  (network time not included)")
        style = self.style.SUCCESS if under >= 95 else self.style.ERROR
        self.stdout.write(style("PASS: requirement met" if under >= 95 else "FAIL: requirement not met"))
