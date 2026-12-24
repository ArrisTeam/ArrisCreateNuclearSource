# -*- coding: utf-8 -*-

from .Armor import PIECES as ARMOR_PIECES
from .IrradiatedAnimals import ENTITIES as IRRADIATED_ANIMALS

RADIATION = "createnuclear:radiation"
DAMAGE_TAG = "createnuclear:radiation"
FAN_DAMAGE_TAG = "createnuclear:fan_radiation"
COLOR = 0xEBCC34
ICON = "createnuclear_radiation"
IODINE = "createnuclear:iodine"
IODINE_COLOR = 7328217
IODINE_ICON = "createnuclear_iodine"
IODINE_RESISTANCE = 1.0

ITEM_DOSES = {
    "createnuclear:uranium_ore": 3.0,
    "createnuclear:deepslate_uranium_ore": 3.0,
    "createnuclear:raw_uranium_block": 27.0,
    "createnuclear:yellowcake": 4.0,
    "createnuclear:enriched_yellowcake": 2.0,
    "createnuclear:raw_uranium": 3.0,
    "createnuclear:uranium_powder": 2.0,
    "createnuclear:uranium_rod": 100.0,
    "create:crushed_raw_uranium": 0.5,
}
STACK_DOSES = {
    "createnuclear:uranium_bucket": 20.0,
}

ARMOR_RESISTANCE = dict((name, 0.25) for name in ARMOR_PIECES)

LEVELS = (10.0, 25.0, 50.0)
AMPLIFIERS = (0, 1, 2, 2)
EFFECT_TICKS = 100
REFRESH_TICKS = 40
CHECK_PERIOD = 20

SPEED_MODIFIER = -0.2
ATTACK_MODIFIER = -0.2
SPEED_MODIFIER_ID = "createnuclear:radiation.speed"

EFFECT_PERIOD = 5
VICINITY_RANGE = 10.0
VICINITY_DOSE = 15.0
VICINITY_TICKS = 300
VICINITY_COOLDOWN = 100
VICINITY_GROUP = 16
RESISTANCE_TICKS = 20

URANIUM_FLUID_DOSE = 5.0
URANIUM_FLUID_TICKS = 100

PIPE_LEAK_FLUID = "createnuclear:uranium"
PIPE_LEAK_DOSE = 40.0
PIPE_LEAK_TICKS = 20
PIPE_LEAK_PERIOD = 5

YELLOWCAKE_FOOD = {"nutrition": 20, "saturation": 0.3, "effectSeconds": 30, "effectAmplifier": 2}

ENTITY_BLACKLIST = frozenset(("minecraft:armor_stand",))
IMMUNE_ENTITIES = IRRADIATED_ANIMALS
EFFECT_PROOF = frozenset(("minecraft:wither", "minecraft:ender_dragon"))


def itemDose(item):
    if not item:
        return 0.0
    name = item.get("newItemName")
    if name in STACK_DOSES:
        return STACK_DOSES[name]
    return ITEM_DOSES.get(name, 0.0) * int(item.get("count", 1) or 0)


def inventoryDose(items):
    return sum(itemDose(item) for item in items or ())


def amplifierFor(dose):
    if dose <= 0:
        return None
    for level, amplifier in zip(LEVELS, AMPLIFIERS):
        if dose < level:
            return amplifier
    return AMPLIFIERS[-1]


def resistanceOf(armorItems):
    total = sum(ARMOR_RESISTANCE.get((item or {}).get("newItemName"), 0.0) for item in armorItems or ())
    return min(1.0, max(0.0, total))


def damageFor(amplifier, resistance=0.0):
    return float(1 << max(0, amplifier)) * (1.0 - resistance)


def speedModifier(amplifier):
    return SPEED_MODIFIER * (amplifier + 1)


def attackMultiplier(amplifier):
    return max(0.0, 1.0 + ATTACK_MODIFIER * (amplifier + 1))


def needsRefresh(current, remainingTicks, amplifier):
    return current is None or current != amplifier or remainingTicks is None or remainingTicks <= REFRESH_TICKS


class Contagion(object):

    def __init__(self):
        self.doses = {}
        self.cooldowns = {}

    def apply(self, entityId, dose, ticks, now):
        self.doses[entityId] = (dose, now + ticks)

    def doseOf(self, entityId, now):
        entry = self.doses.get(entityId)
        if entry is None:
            return 0.0
        if now >= entry[1]:
            del self.doses[entityId]
            return 0.0
        return entry[0]

    def onCooldown(self, entityId, now):
        return now < self.cooldowns.get(entityId, 0)

    def tryVicinity(self, entityId, now):
        if self.onCooldown(entityId, now):
            return False
        self.cooldowns[entityId] = now + VICINITY_COOLDOWN
        self.apply(entityId, VICINITY_DOSE, VICINITY_TICKS, now)
        return True

    def pause(self, entityId, ticks, now):
        entry = self.doses.get(entityId)
        if entry is not None and now < entry[1]:
            self.doses[entityId] = (entry[0], entry[1] + ticks)

    def tracked(self):
        return list(self.doses)

    def forget(self, entityId):
        self.doses.pop(entityId, None)
        self.cooldowns.pop(entityId, None)

    def prune(self, now):
        for entityId, until in list(self.cooldowns.items()):
            if now >= until:
                del self.cooldowns[entityId]
