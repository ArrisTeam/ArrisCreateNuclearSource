# -*- coding: utf-8 -*-

import math

from .Armor import HELMETS
from .FluidEffects import FREEZE_DECAY, FREEZE_SPEED, NITROGEN_BLOCKS, TICKS_TO_FREEZE
from .Radiation import RADIATION

VISION_TEXTURE = "textures/createnuclear/misc/irradiated_vision"
HELMET_IMAGES = ("helmet_new", "helmet_minor_damage", "helmet_crack1", "helmet_crack2", "helmet_almost_broken")
HELMET_TEXTURES = tuple("textures/createnuclear/misc/helmet_vision/" + name for name in HELMET_IMAGES)
HELMET_THRESHOLDS = (0.95, 0.80, 0.60, 0.25)
FADE_STEP = 0.01
FADE_PER_SECOND = 0.6
RADIATION_EFFECT = RADIATION
FROST_TEXTURE = "textures/createnuclear/misc/frost_outline"
FREEZE_IN_PER_SECOND = FREEZE_SPEED * 20.0
FREEZE_OUT_PER_SECOND = FREEZE_DECAY * 20.0
FREEZING_BLOCKS = NITROGEN_BLOCKS
POWDER_SNOW = "minecraft:powder_snow"
POWDER_SNOW_FREEZE = 1
POWDER_SNOW_PER_SECOND = POWDER_SNOW_FREEZE * 20.0
FREEZE_IMMUNE_WEARABLES = frozenset("minecraft:leather_" + piece for piece in ("helmet", "chestplate", "leggings", "boots"))
PLAYER_WIDTH = 0.6
PLAYER_HEIGHT = 1.8
INSIDE_DEFLATE = 1.0e-7


def helmetTexture(remaining, maximum):
    ratio = float(remaining) / maximum if maximum > 0 else 1.0
    for index, threshold in enumerate(HELMET_THRESHOLDS):
        if ratio >= threshold:
            return HELMET_TEXTURES[index]
    return HELMET_TEXTURES[-1]


def visionAlpha(alpha, irradiated, blocked, seconds):
    if blocked:
        return 0.0
    step = FADE_PER_SECOND * max(0.0, seconds)
    return min(1.0, alpha + step) if irradiated else max(0.0, alpha - step)


def frozenTicks(frozen, inside, spectator, seconds, perSecond=FREEZE_IN_PER_SECOND):
    if spectator:
        return 0.0
    seconds = max(0.0, seconds)
    if inside:
        return min(float(TICKS_TO_FREEZE), frozen + perSecond * seconds)
    return max(0.0, frozen - FREEZE_OUT_PER_SECOND * seconds)


def heartFrozenTicks(frozen, inNitrogen, inPowderSnow, canFreeze, spectator, seconds):
    if inNitrogen:
        return frozenTicks(frozen, True, spectator, seconds)
    return frozenTicks(frozen, inPowderSnow and canFreeze, spectator, seconds, POWDER_SNOW_PER_SECOND)


def centerOffset(pos, size, parentPos, parentSize):
    return tuple(pos[axis] + size[axis] / 2.0 - parentPos[axis] - parentSize[axis] / 2.0 for axis in (0, 1))


def sameRect(pos, size, otherPos, otherSize, tolerance=0.1):
    return all(abs(a - b) <= tolerance for a, b in zip(tuple(pos) + tuple(size), tuple(otherPos) + tuple(otherSize)))


def bodyCells(x, y, z):
    half = PLAYER_WIDTH / 2.0
    low = (x - half + INSIDE_DEFLATE, y + INSIDE_DEFLATE, z - half + INSIDE_DEFLATE)
    high = (x + half - INSIDE_DEFLATE, y + PLAYER_HEIGHT - INSIDE_DEFLATE, z + half - INSIDE_DEFLATE)
    spans = [range(int(math.floor(low[axis])), int(math.floor(high[axis])) + 1) for axis in range(3)]
    return [(cellX, cellY, cellZ) for cellX in spans[0] for cellY in spans[1] for cellZ in spans[2]]


def frostAlpha(frozen):
    return min(float(frozen), TICKS_TO_FREEZE) / TICKS_TO_FREEZE if frozen > 0 else 0.0
