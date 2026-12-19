# -*- coding: utf-8 -*-

from .Ores import ORES
from .Palettes import SLABS

DOUBLE_STATE = "create:double"
ENRICHED_SOUL_SOIL = "createnuclear:enriched_soul_soil"
ENRICHING_CAMPFIRE = "createnuclear:enriching_campfire"

SURVIVES = frozenset("createnuclear:" + name for name in (
    "autunite", "autunite_pillar", "layered_autunite", "cut_autunite", "cut_autunite_stairs", "cut_autunite_wall",
    "polished_cut_autunite", "polished_cut_autunite_stairs", "polished_cut_autunite_wall",
    "cut_autunite_bricks", "cut_autunite_brick_stairs", "cut_autunite_brick_wall",
    "small_autunite_brick", "small_autunite_brick_stairs", "small_autunite_brick_wall",
    "enriched_soul_soil", "lead_block", "steel_block", "thorium_block",
    "raw_lead_block", "raw_thorium_block", "raw_uranium_block",
    "reactor_alarm", "reactor_casing", "reactor_controller", "reactor_cooler", "reactor_core", "reactor_fluid_input",
    "reactor_frame", "reactor_output", "reactor_rod_input",
))
DECAYS = frozenset(ORES) | frozenset(SLABS) | frozenset((ENRICHING_CAMPFIRE,))
HANDLED = SURVIVES | DECAYS

POWERS = {
    "minecraft:tnt": 4.0,
    "minecraft:tnt_minecart": 4.0,
    "minecraft:creeper": 3.0,
    "minecraft:creeper/charged": 6.0,
    "minecraft:ender_crystal": 6.0,
    "minecraft:fireball": 1.0,
    "minecraft:wither_skull": 1.0,
    "minecraft:wither_skull_dangerous": 1.0,
    "minecraft:wither": 7.0,
}
NO_DECAY = frozenset(("minecraft:tnt", "minecraft:tnt_minecart"))
ROD_INPUT = "createnuclear:reactor_rod_input"
MIN_RADIUS = 1.0
MAX_RADIUS = 16.0
SOURCE_REACH = 1.5
CHARGED_CREEPER = "minecraft:creeper/charged"
CHARGE_EVENT = "minecraft:become_charged"
CHARGED_KEY = "createnuclear:charged"


def radius(sourceType, center, positions):
    power = POWERS.get(sourceType)
    if power:
        return power
    far = 0.0
    for x, y, z in positions:
        dx, dy, dz = x + 0.5 - center[0], y + 0.5 - center[1], z + 0.5 - center[2]
        far = max(far, (dx * dx + dy * dy + dz * dz) ** 0.5)
    return max(MIN_RADIUS, min(MAX_RADIUS, far))


def _kept(count, radius, random):
    chance = 1.0 / max(MIN_RADIUS, radius)
    return sum(1 for _ in range(count) if random() <= chance)


def drops(name, states, radius, random, randint):
    if name in SURVIVES:
        return [(name, 1)] if random() <= 1.0 / max(MIN_RADIUS, radius) else []
    if name in ORES:
        item, low, high = ORES[name][:3]
        count = _kept(randint(low, high), radius, random)
    elif name in SLABS:
        item, count = name, _kept(2 if (states or {}).get(DOUBLE_STATE) else 1, radius, random)
    elif name == ENRICHING_CAMPFIRE:
        item, count = ENRICHED_SOUL_SOIL, _kept(1, radius, random)
    else:
        return []
    return [(item, count)] if count > 0 else []
