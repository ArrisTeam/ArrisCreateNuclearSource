# -*- coding: utf-8 -*-

import time

USE_REPEAT_SECONDS = 0.25
_lastUse = {}


def cooledDown(playerId):
    now = time.time()
    if now - _lastUse.get(playerId, 0.0) < USE_REPEAT_SECONDS:
        return False
    _lastUse[playerId] = now
    return True


def forget(playerId):
    _lastUse.pop(playerId, None)
