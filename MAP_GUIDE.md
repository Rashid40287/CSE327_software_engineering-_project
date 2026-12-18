# AccessPath v13 – pinned approved Floor 2 SVG and navigation

## Run (fresh install)
Extract in a new folder. On Windows double-click `run.bat`; it installs Python dependencies,
runs migrations, imports the data, then serves the prebuilt React app at http://127.0.0.1:8001/.
See README for the developer / PostgreSQL workflow.

For manual setup in backend: `python manage.py migrate`, then `python manage.py import_nsu_v7`.
The existing `seed_pilot` command delegates to this importer. The package does not ship a database;
a fresh install creates the current maps and development demo accounts automatically.

## Upgrade an existing v11 or v12 database (optional)
1. Stop the server and make a complete backup of the v11/v12 database and media directory.
2. Extract v13 separately. For SQLite, copy your backed-up v11/v12 `backend/db.sqlite3` and
   `backend/media/` into the new backend; for PostgreSQL, configure the existing database
   and make its original media directory available. Keep the backup outside the new folder.
3. Run `python manage.py migrate` and `python manage.py seed_pilot` (or run.bat on Windows).
   The importer automatically detects the original v11 map and applies the alignment update, or verifies and relinks an existing v12 map. All source Floor 2 coordinates and edge costs are checked before relinking. Known stale/missing media is repaired; unknown custom SVG or incompatible geometry is refused.
4. The transaction preserves all existing node/path/lift/layer database PKs, user accounts,
   favourites, saved routes, reports and closures. Two hallway external IDs swap to follow the
   approved graph's generator ordering; attached paths are likewise renamed without changing
   their physical identity. Floor 2 gets the explicit `NSU-Floor2-aligned.svg` active filename to prevent stale browser caches. The old media stays in your backup; no earlier Floor 2 SVG is distributed in this ZIP.
   All three layers receive revision `nsu-v7-r9-aligned` to keep the route graph grouped.
5. Custom map geometry, missing assets, changed topology/costs or surveyed movement paths cause
   the update to refuse rather than overwrite edits. Review those changes manually; do not
   force reseeding. Earlier non-v11 databases are not automatically converted.
   Re-running the command after success preserves user records and administrator edits.

## Approved Floor 2 changes
NAC 202–210 right borders align with NAC 201 at x=453; SAC 205–214 left borders align
with SAC 204 at x=537. Both plaza entrances and the corrected thin outer SAC stairs remain.
The narrowed plaza required repositioning the four central flights inside it; logical
cross-floor links are preserved, though their schematic coordinates have offsets. Floor 1 and
Floor 3 SVGs are byte-identical to v11. The revised graph matches the approved v9 asset,
with 597 nodes and 642 paths. The graph schema version remains 7.

## Verify the active map
- Approved canonical asset: `backend/campus/map_data/nsu_v7/NSU-Floor2-aligned.svg`.
- SHA-256: `6fb863c5c665e46cd22ad2af53fc495f0e84f3d82ef8d8f236b3e046093fb723`.
- `seed_pilot` validates the source checksums, then reads the actual active media and validates Floor 2 route geometry even when a current revision marker exists.
- Open the v13 Windows launcher at http://127.0.0.1:8001/plan, select Floor 2 and look for **Aligned map**. The API supplies the active `/media/maps/NSU-Floor2-aligned.svg` URL (storage may append a suffix if the filename already exists).
- Close earlier running AccessPath windows; use a fresh folder for a demo. Do not open old screenshots or old versions of the app. If an existing database has unsafely modified geometry or an unknown custom SVG, use a fresh install or review it manually, keeping the backup.

## Source and model
The exact three SVGs, nav_graph.json, anchors, CSVs, validation report and source instructions
are in `backend/campus/map_data/nsu_v7/`. All three floors share the 1000 × 1200 canvas.
Each floor is one unified MapLayer (building code NSU); NAC/SAC are separate physical lift owners,
and imported room/door nodes include a wing where identifiable. There are 597 nodes, 642
undirected paths (1,284 traversal directions), 178 searchable destinations and eight lift cars.
The ground map is called Ground Floor, then Floor 2 and Floor 3, matching the v7 source terminology.

- The importer validates unique IDs, endpoints, dimensions, weight and transfer type before writing.
- External IDs preserve original source keys; DB integer IDs continue to power accounts and REST APIs.
- Path.routing_cost preserves v7 SVG/map units to four decimals. It is not a metre distance;
  distance_m is nullable. No metres/minutes are displayed on unsurveyed v7 routes.
- Door thresholds, walk, interior lounge access, individual stair and lift paths come from the source.
- StepFreeRouteStrategy excludes stairs and every non-step-free edge (including door/walk barriers).
- Lift closures block the two vertical links and the three car-entry doorway links.
- Pending reports don't block routes; verified and effective obstacles do. No fictitious active
  closure is installed. The development demonstration report is explicitly labeled DEMO ONLY.
- Route coordinates are stored to 2 decimal places (within 0.005 SVG units of the source).
- Source aliases support F3-NA-311 lookup (actual ID F3-NAC-311).

## What is and isn't surveyed
No verified physical distances, ramp slopes or clear widths have been supplied. v7 models
step-free availability but does not guarantee wheelchair suitability. Every imported path is marked
unverified. The strict verified-wheelchair mode returns no route until actual survey data is entered.
The ground gym's modeled stairs, the lounge-only entrances, and the unconnected Floor 2 gate stair
are preserved from the source. Do not add speculative vertical links. No route is provided for floors
4+; those maps aren't in the v7 package.

## Future map edits and 3D
Keep the SVGs and JSON in sync. Importer protects existing map edits from accidental reseeding. For this specific v11-to-v12 upgrade the original topology is retained after mapping the two hallway IDs.
For a future version, make an explicit migration keyed by external IDs; review all user-linked records
before retiring old map objects. Use Admin for real closures and surveyed attributes, and export
database and media together. If actual scale is established, separate physical distance can be entered;
v7 shortest mode still optimizes the specified map routing cost, including vertical transfer penalties.
3D campus is the original standalone schematic only. Its route overlay is deliberately unavailable
until 3D geometry and coordinate transformations are updated. The v7 2D app is unaffected.

## Verification
`python manage.py test` includes original legacy tests plus v7 domain/REST integration tests
and all 27,843 destination pair cost comparisons. Run `python check.py` from the source map directory
to check the original maps/thresholds/lift anchors and lounge isolation.
