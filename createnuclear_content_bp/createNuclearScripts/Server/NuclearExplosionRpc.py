# -*- coding: utf-8 -*-

from ..QuModLibs.Server import AllowCall, InjectHttpPlayerId

_prefs = {}
DEFAULT = (True, True)


@AllowCall
@InjectHttpPlayerId
def CreateNuclearNukeEffects(playerId, flash, shake):
    if not isinstance(flash, bool) or not isinstance(shake, bool):
        return
    _prefs[playerId] = (flash, shake)


def wantsFlash(playerId):
    return _prefs.get(playerId, DEFAULT)[0]


def wantsShake(playerId):
    return _prefs.get(playerId, DEFAULT)[1]


def forget(playerId):
    _prefs.pop(playerId, None)
