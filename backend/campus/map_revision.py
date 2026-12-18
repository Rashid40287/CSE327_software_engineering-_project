"""Pinned approved map asset identity for AccessPath v13."""
from hashlib import sha256

FLOOR2_NAME = "NSU-Floor2-aligned.svg"
FLOOR2_SHA = "6fb863c5c665e46cd22ad2af53fc495f0e84f3d82ef8d8f236b3e046093fb723"
GRAPH_SHA = "858faec68f5edfcad86c6bfc194fd3aa5bea4ec65b191ab1827e2280c9be640f"
OLD_V12_VERSION = "nsu-v7-r9"
ALIGNED_VERSION = "nsu-v7-r9-aligned"
# Earlier approved preview and original v11 map hashes. Do not distribute old SVGs.
STAIR_ONLY_SHA = "8300d37a1f6bba956d309774889f1c565ef34ec6f94caa2782dd0ec7ca66a6e8"


def source_svg_name(floor):
    return FLOOR2_NAME if str(floor) in ("2", "floor2") else f"floor{floor}.svg" if isinstance(floor, int) else f"{floor}.svg"


def media_svg_name(floor):
    return FLOOR2_NAME if floor == "floor2" else f"nsu_v9_{floor}.svg"


def digest(data):
    return sha256(data).hexdigest()

PREVIOUS_GROUND = "cc9ab4b0e78e7d35551c561b9c8bee76963989a6e815706b4103451845fee749"
