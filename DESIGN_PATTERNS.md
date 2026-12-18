# Design patterns in AccessPath

AccessPath uses **7 design patterns** (the course asks for at least 6).

## Viva cheat sheet: what, where, and in what context

| # | Pattern | What it does in AccessPath | Where (class and file) | Context: when it runs |
|---|---|---|---|---|
| 1 | **Singleton** | One shared copy of the accessibility limits (ramp ≤ 8.33%, width ≥ 900 mm) | `RoutingConfig` in `backend/routing/config.py` | Every route calculation, when filters are made (UC-04) |
| 2 | **Factory** | Picks the routing strategy (shortest / step-free / verified wheelchair) from the user's needs; makes each path filter with its settings | `RoutingStrategyFactory`, `PathFilterFactory` in `backend/routing/factories.py` | Every route calculation (UC-03, UC-04) |
| 3 | **Builder** | Builds the walkable graph step by step (paths → filters → cost → reverse edges → build) | `GraphBuilder` → `CampusGraph` in `backend/routing/graph.py` | Every route calculation, after filters (UC-04) |
| 4 | **Decorator** | Wraps the Dijkstra finder with timing and logging without changing it | `TimingPathFinder`, `LoggingPathFinder` in `backend/routing/finders.py` | Every route search; proves the 2-second performance requirement |
| 5 | **Adapter** | Saved mobility profile → route request; route result → JSON for the React map | `MobilityProfileAdapter`, `RouteResultAdapter` in `backend/routing/adapters.py` | Every route request (UC-04, UC-10, UC-13) |
| 6 | **Facade** | One entry point used by both the REST API and the Admin Panel | `AccessPathFacade` in `backend/campus/services/facade.py` | Every API request and admin action (UC-01 to UC-22) |
| 7 | **Proxy** | Protection proxy: anyone can read closures, only admins can change obstacles | `ObstacleServiceProxy` in `backend/campus/services/proxy.py` | Routing reads (UC-04, UC-06); admin changes (UC-19 to UC-22) |

### How to show it during the viva
The app itself stays a normal route planner for students; the patterns are shown from the code.

1. **One command prints everything:** double-click **`show_patterns.bat`** (or run
   `python manage.py show_patterns` in the `backend` folder). For each pattern it prints what it does, why,
   when it runs, the class and file, and a **live check** computed from the real code (for example the
   Singleton check prints that both calls return the same object id, and the Proxy check shows a guest
   being blocked). It then calculates one real route and lists, in order, which pattern did what.
   One pattern only: `python manage.py show_patterns --pattern Proxy`.
2. **In the code:** in VS Code press **Ctrl + Shift + F** and search **`[PATTERN:`**. Every definition and
   every place a pattern is used is marked, for example `# [PATTERN: Factory]`.
3. **Proxy in action over the API:** a guest calling `POST /api/obstacles/1/resolve/` gets **403**; an
   admin gets 200.
4. **Tests:** `run_tests.bat` (or `python manage.py test`) runs 79 tests; each pattern has its own tests
   (listed under each pattern below).

### Likely questions
- **Why Singleton and not a global variable?** A global could be replaced or copied by accident; the
  Singleton controls creation (thread-safe with a lock) and gives one object every part of the system shares.
- **Why Factory?** RouteService never names a concrete strategy class. A new routing mode is one class
  plus `RoutingStrategyFactory.register(...)` (Open/Closed principle).
- **Builder vs Factory?** The factory decides *which* object to create; the builder assembles *one complex*
  object (the graph) in several optional steps.
- **Decorator vs inheritance?** Timing and logging can be stacked in any order at run time without
  subclassing Dijkstra for every combination.
- **Facade vs Proxy?** The facade simplifies many classes behind one interface; the proxy has the *same*
  interface as ObstacleService and controls access to it.
- **Where is the Strategy pattern?** `RoutingStrategy` and its three classes (from the proposal); it is an
  extra pattern, not counted in the 7 above.

---

## 1. Singleton – `RoutingConfig`

**File:** `backend/routing/config.py`

**Problem.** The ramp-slope limit (8.33 %) and the minimum clear width (900 mm) are used by
filters, strategies and RouteService. If each made its own copy, they could disagree.

**Solution.** `RoutingConfig.__new__` always returns the same instance. Creation is guarded by a
lock (double-checked locking) because Django can serve requests in several threads.

```python
class RoutingConfig:
    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    instance = super().__new__(cls)
                    instance._load_from_settings()
                    cls._instance = instance
        return cls._instance
```

```mermaid
classDiagram
    class RoutingConfig {
        -_instance: RoutingConfig$
        -_lock: Lock$
        +max_ramp_slope_percent: float
        +min_clear_width_mm: int
        +instance()$ RoutingConfig
        +reload()
    }
    PathFilterFactory ..> RoutingConfig : reads
    RouteService --> RoutingConfig : config
```

**Tests:** `routing/tests.py › RoutingConfigSingletonTests` (same object, thread-safe, reload).

---

## 2. Factory – `RoutingStrategyFactory`, `PathFilterFactory`

**File:** `backend/routing/factories.py`

**Problem.** RouteService must choose between Shortest, Step-free and Verified-wheelchair
strategies, and create filters that need values from the config or the obstacle data. If
RouteService called each constructor, adding a mode would mean editing RouteService.

**Solution.** The factories decide which concrete class to create. RouteService only knows the
`RoutingStrategy` and `PathFilter` interfaces. A new mode is added with
`RoutingStrategyFactory.register(NewStrategy)`, without changing existing code (Open/Closed
principle).

```python
@classmethod
def for_request(cls, request) -> RoutingStrategy:
    if request.requires_wheelchair_access:
        return cls.create("verified_wheelchair")
    if request.avoid_stairs:
        return cls.create("step_free")
    return cls.create("shortest")
```

```mermaid
classDiagram
    class RoutingStrategyFactory {
        -_registry: dict$
        +create(mode)$ RoutingStrategy
        +for_request(request)$ RoutingStrategy
        +register(cls)$
    }
    class RoutingStrategy {
        <<interface>>
        +required_filters(config) list
        +edge_cost(path) float
    }
    RoutingStrategy <|.. ShortestRouteStrategy
    RoutingStrategy <|.. StepFreeRouteStrategy
    RoutingStrategy <|.. VerifiedWheelchairRouteStrategy
    RoutingStrategyFactory ..> RoutingStrategy : creates
    class PathFilterFactory {
        +create(key, config, **kw)$ PathFilter
        +create_many(keys, config)$ list
    }
    class PathFilter { <<interface>> +allows(path) bool }
    PathFilter <|.. StairFilter
    PathFilter <|.. RampSlopeFilter
    PathFilter <|.. ClearWidthFilter
    PathFilter <|.. VerificationFilter
    PathFilter <|.. AvailabilityFilter
    PathFilterFactory ..> PathFilter : creates
```

**Tests:** `routing/tests.py › FactoryTests`.

---

## 3. Builder – `GraphBuilder` → `CampusGraph`

**File:** `backend/routing/graph.py`

**Problem.** The graph that Dijkstra searches is built in several optional steps: which paths,
which filters, which cost function, whether to add reverse edges for two-way paths. A single
constructor with all of these would be hard to read and easy to misuse.

**Solution.** A fluent builder. RouteService adds the parts it needs and calls `build()`. The
builder also records *why* each path was left out (`graph.excluded`), and resets itself so it can
be reused.

```python
graph = (GraphBuilder()
         .with_filters(self.build_filters(strategy, request, at))
         .with_cost_function(strategy.edge_cost)
         .build())
```

```mermaid
classDiagram
    class GraphBuilder {
        +from_paths(paths) GraphBuilder
        +with_filter(f) GraphBuilder
        +with_filters(fs) GraphBuilder
        +with_cost_function(fn) GraphBuilder
        +one_way_only() GraphBuilder
        +build(filters, cost_fn) CampusGraph
        +reset() GraphBuilder
    }
    class CampusGraph {
        +adjacency: dict
        +excluded: dict
        +neighbours(node_id) list
    }
    class Edge { +to_node_id +path +cost +reversed }
    GraphBuilder ..> CampusGraph : builds
    CampusGraph *-- Edge
    GraphBuilder ..> PathFilter : applies
```

**Tests:** `routing/tests.py › GraphBuilderTests`.

---

## 4. Decorator – `TimingPathFinder`, `LoggingPathFinder`

**File:** `backend/routing/finders.py`

**Problem.** We need to measure how long each route search takes (performance requirement:
95 % under 2 s) and log searches. Putting timing and logging code inside Dijkstra would mix
concerns.

**Solution.** The decorators implement the same `PathFinder` interface and wrap another finder.
They can be stacked, and RouteService cannot tell whether it has the plain finder or a decorated
one. `__getattr__` forwards attributes, so `last_duration_ms` is still reachable through the
outer decorator.

```python
finder = LoggingPathFinder(TimingPathFinder(DijkstraPathFinder()))
```

```mermaid
classDiagram
    class PathFinder { <<interface>> +find(graph, start, end) list }
    PathFinder <|.. DijkstraPathFinder
    PathFinder <|.. PathFinderDecorator
    PathFinderDecorator o-- PathFinder : inner
    PathFinderDecorator <|-- TimingPathFinder
    PathFinderDecorator <|-- LoggingPathFinder
    class TimingPathFinder { +budget_ms +last_duration_ms }
```

**Tests:** `routing/test_engine.py › DecoratorTests`; `perf_test` command uses the timing.

---

## 5. Adapter – `MobilityProfileAdapter`, `RouteResultAdapter`, `ObstacleAdapter`

**File:** `backend/routing/adapters.py`

**Problem.** Interfaces don't match in two places:
1. The database has a `MobilityProfile` model, but RouteService needs a `RouteRequest`.
   Overrides for one search must not change the saved profile.
2. RouteService returns Python objects (RouteResult, segments, Django models), but React needs
   JSON with per-floor point lists in SVG coordinates.

**Solution.** The adapters convert between them, so the routing engine and the front end never
depend on each other's format.

```python
request = MobilityProfileAdapter(profile).to_route_request(start, end, overrides)
result  = route_service.calculate_route(request)
return RouteResultAdapter.to_dict(result)      # JSON for React
```

```mermaid
classDiagram
    class MobilityProfile { avoid_stairs; avoid_steep_ramps; requires_wheelchair_access }
    class MobilityProfileAdapter { -profile +to_route_request(start, end, overrides) RouteRequest }
    class RouteRequest
    MobilityProfileAdapter o-- MobilityProfile : adaptee
    MobilityProfileAdapter ..> RouteRequest : target
    class RouteResultAdapter { +to_dict(result)$ dict }
    RouteResultAdapter ..> RouteResult : adapts
    RouteResultAdapter ..> ObstacleAdapter
```

**Tests:** `routing/test_engine.py › AdapterTests`, `RouteServiceTests.test_result_adapter_json_shape`.

---

## 6. Facade – `AccessPathFacade`

**File:** `backend/campus/services/facade.py`

**Problem.** A single feature touches many classes (strategies, filters, builder, finder,
obstacle service, proxy, adapters, models). The proposal also requires that *the API and the
Admin Panel use the same obstacle rules*.

**Solution.** One simple interface for every use case. REST views (`campus/api.py`,
`accounts/api.py`) and Django Admin actions (`campus/admin.py`, `accounts/admin.py`) call only
the facade, so neither can skip a rule.

| Facade method | Use case |
|---|---|
| `search_locations` | UC-01 |
| `plan_route` | UC-04, UC-07 |
| `open_saved_route` | UC-13 (includes UC-04) |
| `current_closures` | UC-06 |
| `submit_report` | UC-14 |
| `create_obstacle`, `update_obstacle` | UC-19 |
| `verify_report`, `reject_report` | UC-20, UC-21 |
| `resolve_obstacle` | UC-22 |

```mermaid
classDiagram
    class AccessPathFacade {
        +search_locations(q)
        +plan_route(user, start, end, overrides)
        +open_saved_route(user, saved)
        +current_closures()
        +submit_report(user, desc, path_id, lift_id)
        +verify_report(admin, report, merge)
        +reject_report(admin, report)
        +create_obstacle(admin, target, data)
        +resolve_obstacle(admin, obstacle)
    }
    REST_API_views ..> AccessPathFacade
    Django_Admin ..> AccessPathFacade
    AccessPathFacade ..> RouteService
    AccessPathFacade ..> ObstacleServiceProxy
    AccessPathFacade ..> MobilityProfileAdapter
    AccessPathFacade ..> RouteResultAdapter
```

**Tests:** `accounts/tests.py › FacadeWorkflowTests`, `AdminPanelTests`.

---

## 7. Proxy (protection proxy) – `ObstacleServiceProxy`

**File:** `backend/campus/services/proxy.py`

**Problem.** Security requirement: obstacle data may be changed only by administrators, but
every user (including guests) needs the read methods for routing.

**Solution.** The proxy has the same methods as `ObstacleService`. Read methods are forwarded
directly. Write methods first check `user.is_staff`, then forward with the acting user as the
admin. The facade only ever hands out the proxy, so a new view cannot forget the check.

```python
def resolve_obstacle(self, obstacle):
    self._require_staff("resolve_obstacle")
    return self._real.resolve_obstacle(obstacle, self._user)
```

```mermaid
classDiagram
    class ObstacleServiceProxy {
        -_user
        -_real: ObstacleService
        +effective_obstacles(at)
        +blocked_path_ids(at)
        +create_obstacle(target, data)
        +verify_report(report, existing)
        +reject_report(report)
        +resolve_obstacle(obstacle)
    }
    class ObstacleService {
        +effective_obstacles(at)
        +blocked_path_ids(at)
        +create_obstacle(target, data, admin)
        +verify_report(report, admin, existing)
        +reject_report(report, admin)
        +resolve_obstacle(obstacle, admin)
    }
    ObstacleServiceProxy o-- ObstacleService : real subject
    AccessPathFacade ..> ObstacleServiceProxy
```

**Tests:** `accounts/tests.py › ProxyTests`, `FacadeWorkflowTests.test_cannot_review_twice_or_as_user`.

---

### Also used (from the proposal)
- **Strategy:** `RoutingStrategy` and its three implementations (Figure 8).
- **Service layer:** `ObstacleService` holds all obstacle rules (Figure 9).
