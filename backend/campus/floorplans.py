"""
Draws the pilot SVG plans (campus overview + one plan per floor).

Every plan uses the same 1000 x 600 drawing grid as the node x/y coordinates,
so the React map can put markers and the route line exactly on top.
For the real campus, replace these files with surveyed SVG floor plans in the
admin panel (Map layers -> SVG file) and keep node coordinates in the same units.
"""

from xml.sax.saxutils import escape

CANVAS_W, CANVAS_H = 1000, 600

WALL = "#46515E"
FLOOR = "#FFFFFF"
CORRIDOR = "#E6EBF0"
ROOM = "#F7F9FB"
LIFT = "#D9E4F2"
STAIR = "#ECE7DC"
WC = "#E3F0E8"
TEXT = "#34404D"
MUTED = "#7A8794"
GROUND = "#E9EDE6"
LAWN = "#D5E3CC"
PAVING = "#F4F1EA"
BUILDING = "#C9D2DC"


def _svg(body: str, title: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {CANVAS_W} {CANVAS_H}" '
        f'width="{CANVAS_W}" height="{CANVAS_H}" font-family="Atkinson Hyperlegible, Verdana, sans-serif">'
        f"<title>{escape(title)}</title>{body}</svg>"
    )


def _text(x, y, s, size=17, weight=700, fill=TEXT, anchor="middle"):
    return (f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{fill}" '
            f'text-anchor="{anchor}">{escape(s)}</text>')


def _room(x, y, w, h, label, fill=ROOM, sub=None, door_x=None, door_side="bottom"):
    out = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" stroke="{WALL}" stroke-width="3"/>'
    if door_x is not None:  # door gap on the corridor wall
        dy = y + h if door_side == "bottom" else y
        out += f'<line x1="{door_x - 18}" y1="{dy}" x2="{door_x + 18}" y2="{dy}" stroke="{CORRIDOR}" stroke-width="6"/>'
    cy = y + h / 2 + (0 if sub else 6)
    out += _text(x + w / 2, cy, label)
    if sub:
        out += _text(x + w / 2, cy + 22, sub, size=13, weight=400, fill=MUTED)
    return out


def _stairs(x, y, w, h, label="Stairs"):
    lines = "".join(
        f'<line x1="{x + 8}" y1="{yy}" x2="{x + w - 8}" y2="{yy}" stroke="{MUTED}" stroke-width="2"/>'
        for yy in range(int(y) + 14, int(y + h) - 6, 12))
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{STAIR}" stroke="{WALL}" stroke-width="3"/>'
            + lines + f'<rect x="{x + w/2 - 34}" y="{y + h/2 - 13}" width="68" height="24" fill="{STAIR}"/>'
            + _text(x + w / 2, y + h / 2 + 5, label, size=14))


def _lift(x, y, w, h, label):
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{LIFT}" stroke="{WALL}" stroke-width="3"/>'
            f'<line x1="{x}" y1="{y}" x2="{x + w}" y2="{y + h}" stroke="{MUTED}" stroke-width="1.5"/>'
            f'<line x1="{x + w}" y1="{y}" x2="{x}" y2="{y + h}" stroke="{MUTED}" stroke-width="1.5"/>'
            f'<rect x="{x + 6}" y="{y + h/2 - 14}" width="{w - 12}" height="24" fill="{LIFT}"/>'
            + _text(x + w / 2, y + h / 2 + 4, label, size=14)
            + f'<line x1="{x + w/2 - 18}" y1="{y + h}" x2="{x + w/2 + 18}" y2="{y + h}" stroke="{CORRIDOR}" stroke-width="6"/>')


def floor_plan(building_code: str, building_name: str, level: int, rooms: dict, *,
               lift_b: bool, entrance: str | None, side_entrance: bool = False) -> str:
    """rooms: {"north": [(x0, x1, label)], "south": [...], "main": label, "wc": label}"""
    b = []
    b.append(f'<rect width="{CANVAS_W}" height="{CANVAS_H}" fill="#EEF1F4"/>')
    b.append(f'<rect x="40" y="70" width="920" height="470" fill="{FLOOR}" stroke="{WALL}" stroke-width="6"/>')
    b.append(f'<rect x="60" y="282" width="880" height="56" fill="{CORRIDOR}"/>')
    b.append(_text(70, 50, f"{building_name} – Floor {level}", size=20, anchor="start"))

    # north side
    b.append(_lift(100, 170, 80, 112, "Lift A"))
    if lift_b:
        b.append(_lift(200, 170, 80, 112, "Lift B"))
    else:
        b.append(_room(200, 170, 80, 112, "Store", fill="#F0F0F0"))
    for x0, x1, label in rooms["north"]:
        b.append(_room(x0, 90, x1 - x0, 192, label, door_x=(x0 + x1) / 2))
    b.append(_room(700, 90, 240, 192, rooms["main"], sub="Lecture room", door_x=800))

    # south side
    b.append(_stairs(560, 338, 120, 130))
    b.append(_room(700, 338, 110, 130, "♿ WC", fill=WC, sub="Accessible", door_x=755, door_side="top"))
    b.append(_room(820, 338, 120, 130, rooms["south_room"], door_x=880, door_side="top"))
    if entrance:
        b.append(f'<rect x="430" y="338" width="120" height="202" fill="#F3F6FA" stroke="{WALL}" stroke-width="3"/>')
        b.append(f'<line x1="465" y1="540" x2="515" y2="540" stroke="#EEF1F4" stroke-width="8"/>')
        b.append(_text(490, 440, "Entrance", size=15))
        b.append(_text(490, 460, "lobby", size=15))
        if entrance == "steps":
            b.append(''.join(f'<line x1="455" y1="{y}" x2="525" y2="{y}" stroke="{MUTED}" stroke-width="2"/>'
                             for y in range(548, 584, 8)))
            b.append(_text(580, 575, "4 steps outside", size=13, weight=400, fill=MUTED, anchor="start"))
        else:
            b.append(_text(580, 575, "Ramp outside", size=13, weight=400, fill=MUTED, anchor="start"))
    else:
        b.append(_room(430, 338, 120, 130, rooms["south_extra"], door_x=490, door_side="top"))
    b.append(_room(60, 338, 360, 130, rooms["south_wide"], door_x=240, door_side="top"))
    if side_entrance:
        b.append(f'<line x1="40" y1="395" x2="40" y2="445" stroke="#EEF1F4" stroke-width="10"/>')
        b.append(_text(52, 525, "Side door (ramp)", size=13, weight=400, fill=MUTED, anchor="start"))
    return _svg("".join(b), f"{building_code} floor {level} plan")


def campus_plan() -> str:
    b = [f'<rect width="{CANVAS_W}" height="{CANVAS_H}" fill="{GROUND}"/>']
    # lawns
    b.append(f'<rect x="420" y="60" width="180" height="150" rx="18" fill="{LAWN}"/>')
    b.append(f'<rect x="420" y="400" width="200" height="150" rx="18" fill="{LAWN}"/>')
    b.append(f'<rect x="60" y="60" width="300" height="140" rx="18" fill="{LAWN}"/>')
    # walkways
    for x1, y1, x2, y2 in ((500, 300, 215, 270), (500, 300, 785, 300), (500, 300, 500, 590)):
        b.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{PAVING}" stroke-width="34" stroke-linecap="round"/>')
    b.append(f'<circle cx="500" cy="300" r="62" fill="{PAVING}" stroke="#D8D2C4" stroke-width="2"/>')
    b.append(_text(500, 380, "Central Plaza", size=17))
    # buildings
    b.append(f'<rect x="70" y="300" width="290" height="230" rx="4" fill="{BUILDING}" stroke="{WALL}" stroke-width="3"/>')
    b.append(_text(215, 410, "SAC", size=30))
    b.append(_text(215, 438, "South Academic Building", size=14, weight=400))
    b.append(f'<rect x="640" y="70" width="290" height="200" rx="4" fill="{BUILDING}" stroke="{WALL}" stroke-width="3"/>')
    b.append(_text(785, 165, "NAC", size=30))
    b.append(_text(785, 193, "North Academic Building", size=14, weight=400))
    b.append(_text(500, 590, "Main gate", size=14, weight=400, fill=MUTED))
    b.append(_text(950, 30, "N ↑", size=16, anchor="end"))
    return _svg("".join(b), "Campus overview")
