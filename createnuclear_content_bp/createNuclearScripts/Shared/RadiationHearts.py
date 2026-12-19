# -*- coding: utf-8 -*-

import math
import random

HEART_SIZE = 9
HEART_ADVANCE = 8
PER_ROW = 10
MAX_SLOTS = 30
SLOTS_PANEL = "slots"
LOW_HEALTH = 4
REGEN_PADDING = 5
REGEN_LIFT = 2
SHAKE_SEED = 312871
HURT_BLINK_TICKS = 20
HEAL_BLINK_TICKS = 10
DISPLAY_HOLD_MS = 1000

NORMAL, POISONED, WITHERED, FROZEN = "normal", "poisoned", "withered", "frozen"
BLINKING_KINDS = (NORMAL, POISONED, WITHERED)

SPRITES = {
    "container": 16, "container_blink": 25,
    "normal": 52, "normal_half": 61, "normal_blink": 70, "normal_blink_half": 79,
    "poisoned": 88, "poisoned_half": 97, "poisoned_blink": 106, "poisoned_blink_half": 115,
    "withered": 124, "withered_half": 133, "withered_blink": 142, "withered_blink_half": 151,
    "absorbing": 160, "absorbing_half": 169,
    "frozen": 178, "frozen_half": 187,
}


def heartKind(effects, frozen):
    if "poison" in effects:
        return POISONED
    if "wither" in effects:
        return WITHERED
    return FROZEN if frozen else NORMAL


def rowCount(maxHealth, absorption):
    return int(math.ceil((maxHealth + absorption) / 2.0 / PER_ROW))


ROW_SPACING = 10


def rowHeight(rows):
    return ROW_SPACING


def regenIndex(tick, maxHealth, regenerating):
    return tick % int(math.ceil(maxHealth + REGEN_PADDING)) if regenerating else -1


def _fill(kind, blink, half):
    if blink and kind not in BLINKING_KINDS:
        blink = False
    return "%s%s%s" % (kind, "_blink" if blink else "", "_half" if half else "")


def layout(health, maxHealth, absorption, displayHealth, blinking, kind, regen, tick):
    maxHealth = max(float(maxHealth), float(displayHealth), float(health))
    maxHearts = int(math.ceil(maxHealth / 2.0))
    absorbHearts = int(math.ceil(absorption / 2.0))
    total = maxHearts * 2
    height = rowHeight(rowCount(maxHealth, absorption))
    shaking = health + absorption <= LOW_HEALTH
    rng = random.Random(tick * SHAKE_SEED)
    out = []
    for index in range(maxHearts + absorbHearts - 1, -1, -1):
        row, col = divmod(index, PER_ROW)
        x, y = col * HEART_ADVANCE, -row * height
        if shaking:
            y += rng.randint(0, 1)
        if index < maxHearts and index == regen:
            y -= REGEN_LIFT
        sprites = ["container_blink" if blinking else "container"]
        doubled = index * 2
        if index >= maxHearts:
            extra = doubled - total
            if extra < absorption:
                sprites.append(_fill(WITHERED if kind == WITHERED else "absorbing", False, extra + 1 == absorption))
        if blinking and doubled < displayHealth:
            sprites.append(_fill(kind, True, doubled + 1 == displayHealth))
        if doubled < health:
            sprites.append(_fill(kind, False, doubled + 1 == health))
        out.append((index, x, y, sprites))
    return out


class HealthBlink(object):

    def __init__(self):
        self.lastHealth = None
        self.displayHealth = 0
        self.changedAt = 0
        self.blinkUntil = 0

    def update(self, tick, nowMs, health):
        if self.lastHealth is None:
            self.lastHealth = self.displayHealth = health
            self.changedAt = nowMs
        if health < self.lastHealth:
            self.changedAt = nowMs
            self.blinkUntil = tick + HURT_BLINK_TICKS
        elif health > self.lastHealth:
            self.changedAt = nowMs
            self.blinkUntil = tick + HEAL_BLINK_TICKS
        if nowMs - self.changedAt > DISPLAY_HOLD_MS:
            self.displayHealth = health
            self.changedAt = nowMs
        self.lastHealth = health
        return self.blinkUntil > tick and (self.blinkUntil - tick) // 3 % 2 == 1
