# -*- coding: utf-8 -*-

import math
import time

from ..QuModLibs.Client import Call, clientApi, levelId, playerId
from ..Shared import IrradiatedLand
from .EventListen import listenClientEvent

compFactory = clientApi.GetEngineCompFactory()
EMITTERS = ("createnuclear:irradiated_ambient_near", "createnuclear:irradiated_ambient_far")
CHECK_PERIOD = 10
USE_INTERVAL = 0.25
_emitters = []
_ticks = [0]
_lastUse = [0.0]
_mining = [lambda: False]


def register(ctx):
    if ctx.hasCapability("tap_item_use"):
        from ..CreateSDK.ClientHoldToMine import isMining

        _mining[0] = isMining
    listenClientEvent("OnScriptTickClient", _tick)
    listenClientEvent("ClientItemTryUseEvent", _onItemTryUse)


def _inBiome():
    foot = compFactory.CreatePos(playerId).GetFootPos()
    if not foot:
        return False
    pos = tuple(int(math.floor(value)) for value in foot)
    return compFactory.CreateBiome(levelId).GetBiomeName(pos) == IrradiatedLand.BIOME_NAME


def _tick(_args=None):
    _ticks[0] += 1
    if _ticks[0] % CHECK_PERIOD:
        return
    inside = _inBiome()
    if inside and not _emitters:
        particles = compFactory.CreateParticleSystem(None)
        for name in EMITTERS:
            emitterId = particles.Create(name, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0))
            if emitterId is not None:
                particles.BindEntity(emitterId, playerId, "", (0.0, 0.0, 0.0), (0.0, 0.0, 0.0))
                _emitters.append(emitterId)
    elif not inside and _emitters:
        particles = compFactory.CreateParticleSystem(None)
        for emitterId in _emitters:
            particles.Remove(emitterId)
        del _emitters[:]


def _onItemTryUse(args):
    if (args.get("itemDict") or {}).get("newItemName") != IrradiatedLand.EXTRACTOR or args.get("cancel") or _mining[0]():
        return
    now = time.time()
    if now - _lastUse[0] < USE_INTERVAL:
        return
    _lastUse[0] = now
    Call("CreateNuclearUseExtractor", compFactory.CreateItem(playerId).GetSlotId())
