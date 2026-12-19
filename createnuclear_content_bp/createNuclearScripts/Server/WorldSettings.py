# -*- coding: utf-8 -*-

import time

from ..CreateSDK import Presence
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


def register(_ctx):
    listenServerEvent("DelServerPlayerEvent", _onPlayerLeft)


def _onPlayerLeft(args):
    playerId = (args or {}).get("id")
    for key in [key for key in _lastCall if key[0] == playerId]:
        del _lastCall[key]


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


def _accepts(playerId, endpoint, seconds):
    if not Presence.isReady("server") or not playerId or playerId not in (serverApi.GetPlayerList() or ()):
        return False
    return _cooledDown(playerId, endpoint, seconds)


def _send(playerId):
    Call(playerId, STATE_RPC, Settings.payload(_current(), mayEdit(playerId)))


def _set(key, value):
    values = _current()
    values[key] = value
    compFactory.CreateExtraData(levelId).SetExtraData(Settings.WORLD.storageKey, Settings.WORLD.toStored(values))
    for playerId in serverApi.GetPlayerList() or ():
        _send(playerId)


@AllowCall
@InjectHttpPlayerId
def CreateNuclearWorldSettingsRequest(playerId, *args, **kwargs):
    if args or kwargs or not _accepts(playerId, "request", REQUEST_COOLDOWN):
        return
    _send(playerId)


@AllowCall
@InjectHttpPlayerId
def CreateNuclearWorldSettingsSet(playerId, *args, **kwargs):
    if kwargs or len(args) != 2 or not Settings.WORLD.isValidValue(args[0], args[1]):
        return
    if not _accepts(playerId, "set", SET_COOLDOWN):
        return
    key, value = Settings.WORLD.settingKey(args[0]), args[1]
    if not mayEdit(playerId) or enabled(key) == value:
        _send(playerId)
        return
    _set(key, value)
