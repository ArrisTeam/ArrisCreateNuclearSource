# -*- coding: utf-8 -*-

import time

from ..CreateSDK import Presence
from ..CreateSDK.Log import diagnostic
from ..QuModLibs.Server import AllowCall, Call, InjectHttpPlayerId, getOwnerPlayerId, levelId, serverApi
from ..Shared import Settings
from .EventListen import listenServerEvent

compFactory = serverApi.GetEngineCompFactory()
OPERATOR = 2
REQUEST_COOLDOWN = 0.5
SET_COOLDOWN = 0.2
STATE_RPC = "CreateNuclearWorldSettingsState"

_state = {}
_lastCall = {}
_unwritable = set()


def register(_ctx):
    listenServerEvent("DelServerPlayerEvent", _onPlayerLeft)


def _onPlayerLeft(args):
    playerId = (args or {}).get("id")
    for key in [key for key in _lastCall if key[0] == playerId]:
        del _lastCall[key]


def saveWorldData(key, value):
    if compFactory.CreateExtraData(levelId).SetExtraData(key, value):
        return True
    if key not in _unwritable:
        _unwritable.add(key)
        diagnostic("world data %s cannot be saved" % key)
    return False


def _current():
    values = _state.get("values")
    if values is None:
        values = _state["values"] = Settings.WORLD.fromStored(
            compFactory.CreateExtraData(levelId).GetExtraData(Settings.WORLD.storageKey))
    return values


def enabled(key):
    return bool(_current()[key])


def mayEdit(playerId):
    owner = getOwnerPlayerId()
    if owner:
        return playerId == owner
    return compFactory.CreatePlayer(playerId).GetPlayerOperation() == OPERATOR


def _cooledDown(playerId, endpoint, seconds):
    now = time.time()
    last = _lastCall.get((playerId, endpoint))
    if last is not None and now - last < seconds:
        return False
    _lastCall[(playerId, endpoint)] = now
    return True


def _online(playerId):
    return Presence.isReady("server") and bool(playerId) and playerId in (serverApi.GetPlayerList() or ())


def _send(playerId):
    Call(playerId, STATE_RPC, Settings.payload(_current(), mayEdit(playerId)))


def _set(key, value):
    values = _current()
    values[key] = value
    saveWorldData(Settings.WORLD.storageKey, Settings.WORLD.toStored(values))
    for playerId in serverApi.GetPlayerList() or ():
        _send(playerId)


@AllowCall
@InjectHttpPlayerId
def CreateNuclearWorldSettingsRequest(playerId, *args, **kwargs):
    if not args and not kwargs and _online(playerId) and _cooledDown(playerId, "request", REQUEST_COOLDOWN):
        _send(playerId)


@AllowCall
@InjectHttpPlayerId
def CreateNuclearWorldSettingsSet(playerId, *args, **kwargs):
    if kwargs or len(args) != 2 or not Settings.WORLD.isValidValue(args[0], args[1]):
        return
    if not _online(playerId):
        return
    key, value = Settings.WORLD.settingKey(args[0]), args[1]
    if mayEdit(playerId) and enabled(key) != value:
        _set(key, value)
    elif _cooledDown(playerId, "set", SET_COOLDOWN):
        _send(playerId)
