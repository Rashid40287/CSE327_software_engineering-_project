"""
North South University (Bashundhara campus) – schematic plans for the pilot.

WHAT IS FROM PUBLIC SOURCES (northsouth.edu "Facts about NSU", NSU Library and
Office of Student Affairs pages, Wikipedia):
  * the 7-storey Administrative building is at the west, flanked by two
    10-storey buildings: North Academic (NAC) to the north, South Academic (SAC) to the south
  * the Library (6 floors) is on the south-east side of the campus
  * a bridge connects SAC and NAC (on level 5, confirmed by the project team)
  * Medical Center: SAC level 4. Boys' lounge: SAC level 1. Girls' lounge: NAC level 1.

WHAT IS A PLACEHOLDER UNTIL THE SURVEY: exact building outlines, room positions
and numbers, lift and stair positions, distances, widths, slopes and whether
entrances are step-free. Replace these plans with surveyed SVGs in the admin panel.
All plans use the same 1000 x 600 drawing grid as the node coordinates.
"""

from .floorplans import (
    CANVAS_H, CANVAS_W, CORRIDOR, FLOOR, LIFT, MUTED, ROOM, TEXT, WALL, WC, _lift, _room, _stairs, _svg, _text,
)

LAWN = "#D5E3CC"
PAVING = "#F4F1EA"
BUILDING = "#C9D2DC"
GROUND = "#E9EDE6"


def _note(y=592):
    return _text(CANVAS_W - 12, y, "Schematic – positions to be confirmed by survey", size=12, weight=400,
                 fill=MUTED, anchor="end")


def campus_overview() -> str:
    b = [f'<rect width="{CANVAS_W}" height="{CANVAS_H}" fill="{GROUND}"/>']
    # Bashundhara road on the west, main gate
    b.append(f'<rect x="0" y="0" width="34" height="{CANVAS_H}" fill="#D6D9DD"/>')
    b.append(f'<text x="18" y="300" font-size="13" fill="{MUTED}" text-anchor="middle" '
             f'transform="rotate(-90 18 300)">Road (Block B)</text>')
    # walkways
    for x1, y1, x2, y2 in ((40, 300, 140, 300), (140, 300, 250, 160), (250, 160, 600, 340),
                           (140, 300, 250, 440), (250, 440, 600, 340), (600, 340, 845, 385), (140, 300, 232, 300),
                           (250, 160, 560, 222), (250, 440, 560, 378), (600, 340, 560, 222), (600, 340, 560, 378)):
        b.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{PAVING}" stroke-width="28" stroke-linecap="round"/>')
    b.append(f'<circle cx="140" cy="300" r="40" fill="{PAVING}" stroke="#D8D2C4" stroke-width="2"/>')
    b.append(_text(140, 362, "Entrance", size=14, weight=400))
    b.append(_text(140, 380, "plaza", size=14, weight=400))
    # central courtyard (academic square)
    b.append(f'<ellipse cx="600" cy="300" rx="150" ry="78" fill="{PAVING}" stroke="#D8D2C4" stroke-width="2"/>')
    b.append(f'<ellipse cx="600" cy="300" rx="80" ry="34" fill="{LAWN}"/>')
    b.append(_text(600, 298, "Central courtyard", size=16))
    # buildings
    def building(x, y, w, h, code, name, storeys):
        return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="{BUILDING}" stroke="{WALL}" stroke-width="3"/>'
                + _text(x + w / 2, y + h / 2 - 6, code, size=26)
                + _text(x + w / 2, y + h / 2 + 16, name, size=13, weight=400)
                + _text(x + w / 2, y + h / 2 + 33, storeys, size=13, weight=400, fill=MUTED))
    b.append(building(232, 215, 118, 170, "Admin", "Administration", "7 storeys"))
    b.append(building(360, 40, 560, 150, "NAC", "North Academic Building", "10 storeys"))
    b.append(building(360, 410, 400, 150, "SAC", "South Academic Building", "10 storeys"))
    b.append(building(790, 410, 180, 150, "Library", "NSU Library", "6 floors"))
    # bridge on level 5 between SAC and NAC
    b.append(f'<rect x="690" y="190" width="44" height="220" fill="none" stroke="{WALL}" stroke-width="3" stroke-dasharray="9 6"/>')
    b.append(f'<text x="760" y="300" font-size="13" fill="{TEXT}" font-weight="700">Bridge</text>')
    b.append(f'<text x="760" y="317" font-size="13" fill="{MUTED}">(level 5)</text>')
    b.append(_text(CANVAS_W - 20, 26, "N ↑", size=16, anchor="end"))
    b.append(_text(46, 330, "Main gate", size=13, weight=400, anchor="start"))
    b.append(_note())
    return _svg("".join(b), "North South University – campus overview (schematic)")


def floor_plan(code: str, building_name: str, level: int, names: dict, *, entrance: bool,
               bridge_side: str | None) -> str:
    """names: room key -> label, keys n1..n4 (north side), s1..s3 (south side), wc."""
    b = [f'<rect width="{CANVAS_W}" height="{CANVAS_H}" fill="#EEF1F4"/>',
         f'<rect x="40" y="70" width="920" height="470" fill="{FLOOR}" stroke="{WALL}" stroke-width="6"/>',
         f'<rect x="60" y="282" width="880" height="56" fill="{CORRIDOR}"/>',
         _text(60, 50, f"{building_name} ({code}) – Level {level}", size=20, anchor="start")]
    # north side: two rooms, lift core, two rooms
    b.append(_room(60, 90, 180, 192, names["n1"], door_x=150))
    b.append(_room(240, 90, 180, 192, names["n2"], door_x=330))
    b.append(_lift(430, 170, 70, 112, "Lift 1"))
    b.append(_lift(510, 170, 70, 112, "Lift 2"))
    b.append(f'<rect x="430" y="90" width="150" height="80" fill="#F0F0F0" stroke="{WALL}" stroke-width="3"/>')
    b.append(_text(505, 136, "Service", size=13, weight=400, fill=MUTED))
    if bridge_side == "north":
        b.append(f'<rect x="590" y="90" width="350" height="192" fill="#FFF6D6" stroke="{WALL}" stroke-width="3"/>')
        b.append(f'<line x1="740" y1="70" x2="800" y2="70" stroke="#FFF6D6" stroke-width="10"/>')
        b.append(_text(765, 180, "Bridge to NAC", size=17))
        b.append(_text(765, 202, "level 5", size=13, weight=400, fill=MUTED))
        b.append(f'<line x1="745" y1="282" x2="785" y2="282" stroke="{CORRIDOR}" stroke-width="6"/>')
    else:
        b.append(_room(590, 90, 180, 192, names["n3"], door_x=680))
        b.append(_room(770, 90, 170, 192, names["n4"], door_x=855))
    # south side: stairs, room, washroom, lobby/room, room, stairs
    b.append(_stairs(60, 338, 120, 130, "Stairs"))
    b.append(_room(190, 338, 210, 130, names["s1"], door_x=295, door_side="top"))
    b.append(_room(410, 338, 110, 130, "Washroom", fill=WC, sub=names.get("wc_sub"), door_x=465, door_side="top"))
    if entrance:
        b.append(f'<rect x="530" y="338" width="120" height="202" fill="#F3F6FA" stroke="{WALL}" stroke-width="3"/>')
        b.append(f'<line x1="565" y1="540" x2="615" y2="540" stroke="#EEF1F4" stroke-width="8"/>')
        b.append(_text(590, 435, "Main", size=15))
        b.append(_text(590, 455, "entrance", size=15))
        b.append(_text(590, 575, "Entrance access not yet surveyed", size=12, weight=400, fill=MUTED))
    else:
        b.append(_room(530, 338, 120, 130, names["s2"], door_x=590, door_side="top"))
    if bridge_side == "south":
        b.append(f'<rect x="660" y="338" width="150" height="202" fill="#FFF6D6" stroke="{WALL}" stroke-width="3"/>')
        b.append(f'<line x1="705" y1="540" x2="765" y2="540" stroke="#FFF6D6" stroke-width="10"/>')
        b.append(_text(735, 430, "Bridge to SAC", size=16))
        b.append(_text(735, 452, "level 5", size=13, weight=400, fill=MUTED))
    else:
        b.append(_room(660, 338, 150, 130, names["s3"], door_x=735, door_side="top"))
    b.append(_stairs(820, 338, 120, 130, "Stairs"))
    b.append(_note())
    return _svg("".join(b), f"{code} level {level} (schematic)")
