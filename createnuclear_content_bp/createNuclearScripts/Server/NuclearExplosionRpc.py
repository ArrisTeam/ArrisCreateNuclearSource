# -*- coding: utf-8 -*-

import time

from ..QuModLibs.Server import AllowCall, InjectHttpPlayerId, levelId, serverApi

compFactory = serverApi.GetEngineCompFactory()
_prefs = {}
_shakeEnds = {}
DEFAULT = (True, True)


@AllowCall
@InjectHttpPlayerId
def CreateNuclearNukeEffects(playerId, flash, shake):
    if not isinstance(flash, bool) or not isinstance(shake, bool):
        return
    _prefs[playerId] = (flash, shake)
    if not shake:
        stopShake(playerId)


def wantsFlash(playerId):
    return _prefs.get(playerId, DEFAULT)[0]


def wantsShake(playerId):
    return _prefs.get(playerId, DEFAULT)[1]


def startShake(playerId, intensity, seconds):
    if wantsShake(playerId) and _command("/camerashake add @s %.2f %.2f positional" % (intensity, seconds), playerId):
        _shakeEnds[playerId] = max(_shakeEnds.get(playerId, 0.0), time.time() + seconds)


def stopShake(playerId):
    if _shakeEnds.pop(playerId, 0.0) > time.time():
        _command("/camerashake stop @s", playerId)


def forget(playerId):
    _prefs.pop(playerId, None)
    _shakeEnds.pop(playerId, None)


def _command(command, playerId):
    return bool(compFactory.CreateCommand(levelId).SetCommand(command, playerId))
