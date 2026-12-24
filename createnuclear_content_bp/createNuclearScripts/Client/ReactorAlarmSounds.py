# -*- coding: utf-8 -*-

import time

from ..QuModLibs.Client import AllowCall
from ..Shared.SoundRange import ALARM_REACH
from .EventListen import listenClientEvent
from .LoopingSounds import LoopingSounds, listener

MOST_ALARMS = 1024
_ringing = {"dimension": None, "cells": frozenset()}
_sounds = LoopingSounds("createnuclear.reactor_alarm", ALARM_REACH)


def register(_ctx):
    listenClientEvent("OnScriptTickClient", _tickAlarms)
    listenClientEvent("UnLoadClientAddonScriptsBefore", _onAlarmsUnload)


def _whole(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value == value and value == int(value)


def _cell(value):
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        return None
    try:
        return tuple(int(part) for part in value) if all(_whole(part) for part in value) else None
    except OverflowError:
        return None


@AllowCall
def CreateNuclearRingingAlarms(dimensionId, alarms):
    if not isinstance(dimensionId, int) or isinstance(dimensionId, bool) or not isinstance(alarms, (list, tuple)) \
            or len(alarms) > MOST_ALARMS:
        return
    cells = frozenset(_cell(value) for value in alarms)
    if None not in cells:
        _ringing["dimension"], _ringing["cells"] = dimensionId, cells


def _tickAlarms(_args=None):
    if not (_ringing["cells"] or _sounds.playing or _sounds.stopping):
        return
    now, heardBy = time.time(), listener()
    cells = _ringing["cells"] if heardBy[2] == _ringing["dimension"] else frozenset()
    for cell in [cell for cell in _sounds.playing if cell not in cells]:
        _sounds.set(cell, None, False, now)
    for cell in cells:
        _sounds.set(cell, cell, True, now, heardBy)
    _sounds.flush(now)


def _onAlarmsUnload(_args=None):
    _ringing["dimension"], _ringing["cells"] = None, frozenset()
    _sounds.forget()
