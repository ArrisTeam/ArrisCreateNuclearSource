# -*- coding: utf-8 -*-

import random

from ..QuModLibs.Server import System as GameSystem, levelId, serverApi
from ..Shared import DropSpread

compFactory = serverApi.GetEngineCompFactory()
_rules = {}


def dropItemStack(item, dimensionId, pos):
    for count, at, motion in DropSpread.containerDrops(int(item.get("count", 1) or 1), pos, random.random, random.randint):
        _spawn(dict(item, count=count), dimensionId, at, motion)


def popResource(item, dimensionId, pos):
    if not gameRule("option_info", "tile_drops"):
        return
    at, motion = DropSpread.resourceDrop(pos, random.random)
    _spawn(item, dimensionId, at, motion)


def gameRule(group, name):
    if "read" not in _rules:
        game = compFactory.CreateGame(levelId)
        _rules["read"] = game.GetGameRulesInfoServer() or {}
        game.AddTimer(0.0, _forgetRules)
    return bool((_rules["read"].get(group) or {}).get(name, True))


def _forgetRules():
    _rules.clear()


def _spawn(item, dimensionId, at, motion):
    entityId = GameSystem.CreateEngineItemEntity(item, dimensionId, at)
    if entityId:
        compFactory.CreateActorMotion(entityId).SetMotion(motion)
