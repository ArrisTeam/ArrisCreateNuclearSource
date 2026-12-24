# -*- coding: utf-8 -*-

from ..QuModLibs.Server import Call, levelId, serverApi
from ..Shared import SoundRange
from ..Shared.Reactor import ALARM
from .EventListen import listenServerEvent

compFactory = serverApi.GetEngineCompFactory()
TELL_TICKS = 10
MARGIN = 32.0
_ringing = set()
_orders = {}
_told = {}
_clock = {"ticks": 0, "now": False}


def register():
    listenServerEvent("ClientLoadAddonsFinishServerEvent", _onClientReady)
    listenServerEvent("DelServerPlayerEvent", _onListenerLeft)


def changed():
    _clock["now"] = True


def order(dimensionId, pos, powered):
    key = dimensionId, tuple(pos)
    if _orders.get(key) != powered:
        _orders[key] = powered
        changed()


def gone(key):
    _ringing.discard(key)
    _orders.pop(key, None)
    changed()


def tick(alarms, isPowered):
    _clock["ticks"] += 1
    if not _clock["now"] and _clock["ticks"] % TELL_TICKS:
        return
    _clock["now"] = False
    for key in alarms:
        _orders.pop(key, None)
        _set(key, isPowered(*key))
    for key, powered in _orders.items():
        _set(key, powered)
    for key in [key for key in _ringing if key not in alarms and not _standing(*key)]:
        _ringing.discard(key)
    if _ringing or _told:
        _tell()


def _set(key, powered):
    if powered:
        _ringing.add(key)
    else:
        _ringing.discard(key)


def _standing(dimensionId, pos):
    if not compFactory.CreateChunkSource(levelId).CheckChunkState(dimensionId, pos):
        return True
    return (compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dimensionId) or {}).get("name") == ALARM


def _tell():
    for playerId in serverApi.GetPlayerList() or ():
        dimensionId = compFactory.CreateDimension(playerId).GetEntityDimensionId()
        position = compFactory.CreatePos(playerId).GetFootPos()
        near = tuple(sorted(pos for dimension, pos in _ringing if dimension == dimensionId and position
                            and SoundRange.within(position, pos, SoundRange.ALARM_REACH + MARGIN)))
        news = (dimensionId, near) if near else None
        if news != _told.get(playerId):
            Call(playerId, SoundRange.ALARMS_RPC, dimensionId, [[int(part) for part in pos] for pos in near])
            if news is None:
                del _told[playerId]
            else:
                _told[playerId] = news


def _onClientReady(args):
    _told[(args or {}).get("playerId")] = ()
    changed()


def _onListenerLeft(args):
    _told.pop((args or {}).get("id"), None)
