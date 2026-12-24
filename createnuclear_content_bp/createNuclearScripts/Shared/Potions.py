# -*- coding: utf-8 -*-

import math
from collections import OrderedDict

from .Radiation import ATTACK_MODIFIER, IODINE, IODINE_RESISTANCE, RADIATION, SPEED_MODIFIER

NAMESPACE = "createnuclear"
POTIONS = OrderedDict([
    ("potion_of_radiation_1", (RADIATION, 900, 0)),
    ("potion_of_radiation_augment_1", (RADIATION, 1800, 0)),
    ("potion_of_radiation_2", (RADIATION, 410, 1)),
    ("potion_of_iodine", (IODINE, 900, 0)),
    ("potion_of_iodine_augment", (IODINE, 1800, 0)),
])
AWKWARD = "minecraft:potion_type:awkward"
BREWING = (
    (AWKWARD, "createnuclear:enriched_yellowcake", "potion_of_radiation_1"),
    ("potion_of_radiation_1", "minecraft:redstone", "potion_of_radiation_augment_1"),
    ("potion_of_radiation_1", "minecraft:glowstone_dust", "potion_of_radiation_2"),
    (AWKWARD, "minecraft:dried_kelp", "potion_of_iodine"),
    ("potion_of_iodine", "minecraft:redstone", "potion_of_iodine_augment"),
)
AWKWARD_BY_KIND = {"splash": "minecraft:splash_potion:4", "lingering": "minecraft:lingering_potion:4"}
MODIFIERS = {
    RADIATION: (("movement_speed", SPEED_MODIFIER, True), ("attack_damage", ATTACK_MODIFIER, True)),
    IODINE: (("irradiated_resistance", IODINE_RESISTANCE, False),),
}
USE_TICKS = 32
ROMAN = ("", " II", " III", " IV", " V")


def itemName(name):
    return "%s:%s" % (NAMESPACE, name)


def ingredient(name):
    return name if ":" in name else itemName(name)


def duration(ticks):
    seconds = ticks // 20
    return "%d:%02d" % (seconds // 60, seconds % 60)


def effectLine(effectName, ticks, amplifier):
    return u"%s%s (%s)" % (effectName, ROMAN[amplifier] if amplifier < len(ROMAN) else u" %d" % (amplifier + 1),
                           duration(ticks))


def modifierLines(effect, amplifier, texts):
    lines = [u"", u"§5" + texts["whenDrank"]]
    for attribute, amount, scaled in MODIFIERS[effect]:
        value = amount * (amplifier + 1) * (100 if scaled else 1)
        number = (u"%.2f" % abs(value)).rstrip(u"0").rstrip(u".")
        lines.append(u"%s%s%s %s" % (u"§9+" if value > 0 else u"§c-", number, u"%%" if scaled else u"", texts[attribute]))
    return lines


SPLASH, LINGERING = "splash", "lingering"
THROWN_KINDS = (SPLASH, LINGERING)
THROWN_REAGENTS = {SPLASH: "minecraft:gunpowder", LINGERING: "minecraft:dragon_breath"}
SPLASH_RANGE = 4.0
SPLASH_HEIGHT = 2.0
MIN_EFFECT_TICKS = 20
LINGERING_RADIUS = 3.0
LINGERING_RADIUS_ON_USE = -0.5
LINGERING_MIN_RADIUS = 0.5
LINGERING_WAIT = 10
LINGERING_DURATION = 600
LINGERING_PERIOD = 5
LINGERING_REAPPLY = 20
LINGERING_HEIGHT = 0.5
CLOUD_RADII = (0.5, 1.0, 1.5, 2.0, 2.5, 3.0)


def thrownName(kind, name):
    return "%s_%s" % (kind, name)


def projectileName(kind, name):
    return "thrown_" + thrownName(kind, name)


PROJECTILES = dict((itemName(projectileName(kind, name)), (kind, name)) for kind in THROWN_KINDS for name in POTIONS)
THROWN_ITEMS = dict((itemName(thrownName(kind, name)), (kind, name)) for kind in THROWN_KINDS for name in POTIONS)
DISPENSE_POWER = 1.375
DISPENSE_INACCURACY = 3.0


def thrownBrewing():
    out = []
    for kind in THROWN_KINDS:
        for inputName, reagent, output in BREWING:
            source = AWKWARD_BY_KIND[kind] if inputName == AWKWARD else itemName(thrownName(kind, inputName))
            out.append((kind, source, reagent, thrownName(kind, output)))
    return out


def thrownTicks(kind, ticks):
    return ticks // 4 if kind == LINGERING else ticks


def splashTicks(ticks, distanceSq, direct):
    if not direct and distanceSq >= SPLASH_RANGE * SPLASH_RANGE:
        return 0
    factor = 1.0 if direct else 1.0 - math.sqrt(distanceSq) / SPLASH_RANGE
    return int(factor * ticks + 0.5)


def cloudBucket(radius):
    for bucket in CLOUD_RADII:
        if radius <= bucket + 1e-9:
            return bucket
    return CLOUD_RADII[-1]


class EffectCloud(object):

    def __init__(self):
        self.age = 0
        self.radius = LINGERING_RADIUS
        self.victims = {}

    def advance(self):
        self.age += 1
        if self.age >= LINGERING_WAIT + LINGERING_DURATION:
            return False
        if self.age < LINGERING_WAIT:
            return True
        self.radius -= LINGERING_RADIUS / LINGERING_DURATION
        return self.radius >= LINGERING_MIN_RADIUS

    def settling(self):
        if self.age < LINGERING_WAIT or self.age % LINGERING_PERIOD:
            return False
        for entityId, until in list(self.victims.items()):
            if self.age >= until:
                del self.victims[entityId]
        return True

    def reach(self, entityId, distanceSq):
        if entityId in self.victims or distanceSq > self.radius * self.radius:
            return False
        self.victims[entityId] = self.age + LINGERING_REAPPLY
        self.radius += LINGERING_RADIUS_ON_USE
        return True

    def alive(self):
        return self.radius >= LINGERING_MIN_RADIUS
