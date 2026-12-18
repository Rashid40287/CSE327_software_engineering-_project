# NSU campus navigation · revision 9 (graph schema 7)

## Lounge access and room proportions

The shared-wall doors of F1-NAC-WC-2 and F1-PRAYER-NAC lead into F1-FEMALE-LOUNGE. F1-SAC-WC-2 and F1-PRAYER-SAC open into F1-MALE-LOUNGE. Each en suite has one door. The door links to its room and the lounge center via an interior edge. Use the access_via field to identify these links. An indoor router that forbids traversal through all rooms must allow the owning lounge when going to or from its en suites. The lounge itself has one public door.

Floor 2 has continuous classroom runs along both sides of the plaza. NAC 202–210 and SAC 205–214 extend from y=493 to y=838, with uniform pitch in each run. The right edge of NAC 202–210 aligns to NAC 201 (x=453); the left edge of SAC 205–214 aligns to SAC 204 (x=537). Plaza entries remain at (423,481) and (567,481). The plaza now spans x=453 to x=537. All four central flights fit in the narrower plaza, retaining their staircase order and logical transfer links; their cross-floor landing positions are schematic offsets, not survey measurements.

All eight lift cars on each floor have a 51 × 15 box. Each car, sliding threshold and transfer point share the same position on all three floors. Floor 2 outer SAC Stair 1 and Stair 2 are 51 × 15, with the gap preserved. Shared origins in SVG units are NAC 1 (315, 466), NAC 2 (315, 638), SAC 1 (624, 484) and SAC 2 (624, 658). Use the bundled anchors.json and nav_graph.json together with the revised SVGs.

WC 1 keeps its width and height in each wing on all floors. The second-floor NAC WC 1 starts 6 units lower, with a corresponding adjustment to the exam hall and 201. On Ground, the upper toilets and adjacent club offices, Cafeteria 1 and the lower lounge-side washrooms were adjusted to fit the relocated cores. The photo registration is retained for reference. Check the revised ground-floor outlines and openings on site.

| Rooms | Width | Previous height | Revised height per room |
| --- | ---: | ---: | ---: |
| NAC 214–216 | 51 | 34.33 | 51.67 |
| SAC 215–216 | 51 | 52 | 67.5 |
| NAC 309–310 | 51 | 31 | 57 |
| SAC 311 and 313 | 51 | 31 | 46.5 |

Dimensions are schematic SVG units rounded to two decimals. The tests check for continuous rows, the original WC 1 sizes and alignment of all 24 lift boxes and doors.

Run python check.py for isolation checks. Both routing modes must fail to reach any of the four attached rooms from outside if the corresponding lounge entrance is removed.


The three SVGs share the same 1000 × 1200 frame. The garden photo looks back toward Admin, so the photo's left SAC wing appears on the right in the maps.

## Physical corrections

- Each of the four shared core envelopes contains two lift cars and one stair. Cars A and B sit side by side along the corridor wall. Each has its own sliding threshold and cross-floor connection. A/B are map labels pending confirmation of posted names.
- The NAC 211 and NAC 311 halls span their corridors. SAC 201/202 and 301/302 sit side by side with 203 and 303 at the return. The original sketch order 301, 302, 304, 303, 305 is retained on the NAC side.
- Gallery 2 on the NAC side and Gallery 1 on the SAC side have open access from the upper plaza only. IDs retain AUDITORIUM for integration. Confirm numbering locally.
- The two short stair symbols link Ground and Plaza. The two longer flights link the Plaza to the third-floor garden landing. The upper landing connects both wing entries, with a planted seating walk continuing toward Admin. The open void and planting beds are excluded from routing.
- The separate Floor 2 gate stair remains a destination only. Its ground landing is still unknown. No speculative link was added.

## Integration

Keep these SVGs and nav_graph.json together. Migrate the older lift IDs to individual 1A, 1B, 2A and 2B IDs per wing. Use F3-NAC-311 for the exam hall. The Python router also accepts F3-NA-311. For shared spaces, use F2-UPPER-PLAZA, F2-PLAZA, F3-BRIDGE and F3-GARDEN. Entry nodes include F3-NAC-ENTRANCE and F3-SAC-ENTRANCE. Hallway IDs can change on rebuild.

The graph is undirected. For lift-only routing filter edges on step_free. Ground gym access remains excluded in that mode. Weights are SVG distances with assumed per-floor transfer penalties of 95 for lifts and 58 for stairs. Teal swing arcs are based on ground-plan symbols or gaps. Brown arcs are inferred. All hinge directions, widths, landing geometry and accessibility need campus verification. No measured clearances or live lift status are available. The map is for testing only.

## Reproduction

Run from the extracted directory with Python 3.10 or later.

    python check.py
    python route.py F2-NAC-211 F2-AUDITORIUM-2
    python route.py F2-UPPER-PLAZA F3-GARDEN
    python route.py F2-UPPER-PLAZA F3-GARDEN --step-free

Run python generate.py to regenerate the SVGs, JSON graph, validation report and CSVs from the source geometry. It overwrites these outputs. Then run python check.py. The tests check graph connectivity, modeled walls, room thresholds, cross-floor coordinates and selected routes. Render each SVG at width 4000 with Inkscape, for example inkscape floor2.svg -w 4000 -o floor2.png. The sole Floor 2 SVG is NSU-Floor2-aligned.svg, byte-identical to the approved asset. The v11_baseline_graph.json and v11_floor2.sha256 are upgrade inputs only; the old SVG is not distributed. The application pins the approved graph and Floor 2 checksums in campus/map_revision.py. If deliberately editing the map in future, regenerate the graph, review geometries and update those checksums only after approval.
