# -*- coding: utf-8 -*-

import math

FACING = {0: (0, -1, 0), 1: (0, 1, 0), 2: (0, 0, -1), 3: (0, 0, 1), 4: (-1, 0, 0), 5: (1, 0, 0)}
LAUNCH_OFFSET = 0.7
LAUNCH_LIFT = 0.1
DROP_SIDE = 0.06
DROP_LOWEST, DROP_HIGHEST = -0.28, -0.15
INACCURACY_SCALE = 0.0172275


def front(pos, facing):
    offset = FACING.get(facing)
    if offset is None:
        return None
    return tuple(p + o for p, o in zip(pos, offset))


def dispensed(oldItem, newItem, names):
    oldName = (oldItem or {}).get("newItemName")
    if oldName not in names:
        return None
    newItem = newItem or {}
    if newItem.get("newItemName") == oldName and int(newItem.get("count") or 0) >= int(oldItem.get("count") or 0):
        return None
    return oldName


def launchPosition(pos, facing):
    return tuple(p + 0.5 + LAUNCH_OFFSET * s for p, s in zip(pos, FACING[facing]))


def ejected(pos, launch):
    aside, lifted, along = (p - q for p, q in zip(pos, launch))
    return abs(aside) <= DROP_SIDE and abs(along) <= DROP_SIDE and DROP_LOWEST <= lifted <= DROP_HIGHEST


def distanceSq(a, b):
    return sum((p - q) ** 2 for p, q in zip(a, b))


def launchVelocity(facing, power, inaccuracy, rand):
    raw = tuple(float(c) for c in FACING[facing])
    raw = (raw[0], raw[1] + LAUNCH_LIFT, raw[2])
    length = math.sqrt(sum(c * c for c in raw))
    spread = INACCURACY_SCALE * inaccuracy
    return tuple((c / length + spread * (rand.random() - rand.random())) * power for c in raw)


def projectileParam(velocity):
    speed = math.sqrt(sum(c * c for c in velocity))
    return tuple(c / speed for c in velocity), speed
