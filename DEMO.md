# AccessPath 3D demo

Open AccessPath-3D.html in Chrome or Edge, offline. Or start run.bat and choose 3D campus.
Building opens first. The surrounding facade is illustrative. Choose a floor to remove the exterior. Use All floors for the exploded view. Drag to orbit, Shift-drag to pan, scroll to zoom. The play button rotates and the curved arrow resets.
The model uses the three v13 SVGs. Walls are 16 SVG units high and 1.3 units thick, visually equivalent to about 3.2 m and 0.26 m at an assumed scale of 0.2 m/unit. Stairs, slab edges, openings and layer spacing are illustrative. The existing route planner remains in 2D. This demo replaces the former first-person preview.
To rebuild after changing the source SVGs run python build_demo.py then npm run build:django in frontend.
