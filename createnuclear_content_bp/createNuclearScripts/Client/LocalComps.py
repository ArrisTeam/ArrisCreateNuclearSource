# -*- coding: utf-8 -*-

from ..QuModLibs.Client import clientApi, levelId

_INVALID_IDS = (None, "", "-1", -1)
_cache = {}


def register(_ctx):
    _cache.clear()


def localPlayer():
    playerId = _cache.get("player")
    if playerId is None:
        playerId = clientApi.GetLocalPlayerId()
        if playerId in _INVALID_IDS:
            return playerId
        _cache["player"] = playerId
    return playerId


def playerComp(kind):
    key = ("player", kind)
    comp = _cache.get(key)
    if comp is None:
        playerId = localPlayer()
        comp = getattr(clientApi.GetEngineCompFactory(), "Create" + kind)(playerId)
        if playerId in _INVALID_IDS:
            return comp
        _cache[key] = comp
    return comp


def levelComp(kind):
    key = ("level", kind)
    comp = _cache.get(key)
    if comp is None:
        comp = _cache[key] = getattr(clientApi.GetEngineCompFactory(), "Create" + kind)(levelId)
    return comp
