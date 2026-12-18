# AccessPath map: North South University pilot

The app ships with a **schematic** map of North South University (Plot 15, Block B, Bashundhara R/A,
Dhaka 1229): the campus overview, plus the **South Academic Building (SAC)** and **North Academic
Building (NAC)**, levels 1–5, joined by the level-5 bridge. It is loaded by
`python manage.py seed_pilot` (run automatically by `run.bat`).

## What is real and what is a placeholder

| Real (public sources or confirmed by the team) | Placeholder until the survey |
|---|---|
| Admin building at the west (7 storeys), NAC to the north and SAC to the south (10 storeys each) | Exact building outlines and the walkways between them |
| Library on the south-east side (6 floors) | Room positions and room numbers (`SAC 101`–`SAC 507` etc.) |
| Bridge between SAC and NAC on **level 5** | Where the lifts and stairs are, and how many |
| Medical Center: SAC level 4. Boys' Lounge: SAC level 1. Girls' Lounge: NAC level 1 | Every distance, door width and ramp slope |
| | Whether entrances are step-free |
| | **SAC Lift 2 "out of order"** is a demo closure for the presentation |

Sources: NSU "Facts about NSU" (northsouth.ac.bd/about/facts.html), NSU Office of Student Affairs
(institutions.northsouth.edu), NSU Library (northsouth.edu/library.html), Wikipedia.

Because nothing has been measured yet, **every path is saved as "not surveyed"** (no width, no
slope, `accessibility verified` off). So:
- **Shortest** and **step-free** routes work, and the app shows a yellow **"Not fully surveyed"**
  caution on them.
- The **verified wheelchair** mode finds no route until surveyed paths are entered. This is
  deliberate: the app never claims a path is wheelchair-safe without a survey.

## Replacing the placeholders (the map job)

1. **Survey** SAC and NAC levels 1–5 and the campus. Record: rooms, entrances, lifts, stairs, door
   widths (mm), ramp slopes (%), distances (m), and which lifts serve which levels. Note anything
   with steps.
2. **Draw** each map as SVG on a **1000 × 600** canvas (Inkscape, Figma or draw.io): `NSU campus`,
   `SAC Level 1`–`5`, `NAC Level 1`–`5`.
3. **Upload** them: admin panel → **Map layers** → open each map → **SVG file**.
4. **Move the places**: admin → **Nodes**. Set each room, entrance, lift stop, stair landing and
   corridor point to its x/y on the new drawing (same 1000 × 600 units). Rename rooms to the real
   numbers. Tick **is searchable** for places people look for.
5. **Fix the paths**: admin → **Paths**. Enter the real distance, slope and clear width. Change the
   type where needed (an entrance with steps is `stairs`, a ramp is `ramp`). Tick **accessibility
   verified** only for paths checked on site.
6. **Remove the demo closure** (admin → Obstacles → resolve "SAC Lift 2") when it isn't needed.
7. **Save the work** so it survives a database reset:
   ```
   python manage.py dumpdata campus --indent 2 > nsu_map.json
   ```
   Keep `backend/media/maps/` too. Load it on another computer with `python manage.py loaddata nsu_map.json`.

Leave unknown values **empty**. An empty value makes the app avoid that path in the stricter modes,
which is safer than a guess.

## Where the map lives in the code

- `backend/campus/nsu_plans.py`: draws the schematic NSU plans.
- `backend/campus/management/commands/seed_pilot.py`: creates the NSU places and paths.
- `backend/campus/management/commands/seed_demo.py`: a small **fictional** campus used only by the
  automated tests (so the tests don't change when the real map does).
- `frontend/src/components/MapViewer.jsx`: shows any map layer and the route on top.
