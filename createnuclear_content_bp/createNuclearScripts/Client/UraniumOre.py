# -*- coding: utf-8 -*-

import random
import time

from ..QuModLibs.Client import clientApi, levelId
from ..Shared import UraniumOre
from . import LocalComps
from .EventListen import listenClientEvent

compFactory = clientApi.GetEngineCompFactory()
_particles = compFactory.CreateParticleSystem(None)
_ORES = frozenset(UraniumOre.ORES)
_SPECTATOR = clientApi.GetMinecraftEnum().GameType.Spectator
USE_REPEAT_SECONDS = 0.2
_LOOK_PERIOD = 10
_lastUse = [0.0]
_under = [None, False]
_ticks = [0]


def register(_ctx):
    listenClientEvent("BlockAnimateRandomTickEvent", _onAnimateTick)
    listenClientEvent("StartDestroyBlockClientEvent", _onStartDestroy)
    listenClientEvent("ClientBlockUseEvent", _onUse)
    listenClientEvent("OnScriptTickClient", _onTick)


def _sparkle(blockPos):
    blockInfo = LocalComps.levelComp("BlockInfo")
    for face in UraniumOre.FACES:
        neighbor = (blockPos[0] + face[0], blockPos[1] + face[1], blockPos[2] + face[2])
        if (blockInfo.GetBlock(neighbor) or ("",))[0] != "minecraft:air":
            continue
        pos = UraniumOre.particlePos(blockPos, face, (random.random(), random.random(), random.random()))
        _particles.Create(UraniumOre.PARTICLE, pos, (0, 0, 0))


def _onAnimateTick(args):
    if args.get("blockName") in _ORES and args.get("auxData"):
        _sparkle(tuple(int(v) for v in args["blockPos"]))


def _onStartDestroy(args):
    if args.get("blockName") in _ORES and args.get("playerId") == LocalComps.localPlayer():
        _sparkle(tuple(int(v) for v in args["pos"]))


def _onUse(args):
    if args.get("blockName") not in _ORES or args.get("playerId") != LocalComps.localPlayer():
        return
    now = time.time()
    if now - _lastUse[0] >= USE_REPEAT_SECONDS:
        _lastUse[0] = now
        _sparkle((args["x"], args["y"], args["z"]))


def _onTick(_args=None):
    _ticks[0] += 1
    foot = LocalComps.playerComp("Pos").GetFootPos()
    if not foot:
        return
    cell = UraniumOre.blockUnder(foot)
    if cell != _under[0] or _ticks[0] % _LOOK_PERIOD == 0:
        _under[0] = cell
        _under[1] = (LocalComps.levelComp("BlockInfo").GetBlock(cell) or ("",))[0] in _ORES
    if not _under[1] or _ticks[0] % 3 == 0 or LocalComps.playerComp("Player").isSneaking() \
            or LocalComps.levelComp("Game").GetPlayerGameType(LocalComps.localPlayer()) == _SPECTATOR:
        return
    _sparkle(cell)
