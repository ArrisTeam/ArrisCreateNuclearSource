# -*- coding: utf-8 -*-

import math

POSITIONAL = 0
POSITIONAL_REACH = 15.5
BANDS = 5
HYSTERESIS = 0.2
RUNNING_REACH, ALARM_REACH = 16.0, 160.0
ALARMS_RPC = "CreateNuclearRingingAlarms"


def bandOf(distance, reach, current=None):
    if distance <= POSITIONAL_REACH:
        return POSITIONAL
    if distance >= reach:
        return None
    level = (1.0 - distance / float(reach)) * BANDS
    if current and current - 0.5 - HYSTERESIS <= level < current + 0.5 + HYSTERESIS:
        return current
    if level < 0.5:
        return None
    return min(BANDS, int(math.floor(level + 0.5)))


def within(listener, blockPos, reach):
    return sum((a - b - 0.5) ** 2 for a, b in zip(listener, blockPos)) <= reach * reach


def volumeOf(band):
    return 1.0 if band == POSITIONAL else band / float(BANDS)


def started(musicId):
    return bool(musicId) and not str(musicId).startswith("-")
