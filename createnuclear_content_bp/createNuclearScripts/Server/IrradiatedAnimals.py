# -*- coding: utf-8 -*-

import json

from ..QuModLibs.Server import levelId, serverApi
from ..Shared import IrradiatedAnimals
from .EventListen import listenServerEvent

compFactory = serverApi.GetEngineCompFactory()
_MESSAGE = "/tellraw @s %s" % json.dumps({"rawtext": [{"translate": IrradiatedAnimals.TAMING_WIP_KEY}]})


def register(_ctx):
    listenServerEvent("PlayerDoInteractServerEvent", _onInteract)


def _onInteract(args):
    item = args.get("itemDict") or {}
    if item.get("newItemName") != IrradiatedAnimals.YELLOWCAKE:
        return
    entityId, playerId = args.get("interactEntityId"), args.get("playerId")
    if not entityId or not playerId:
        return
    if compFactory.CreateEngineType(entityId).GetEngineTypeStr() not in IrradiatedAnimals.TAMING_REFUSERS:
        return
    compFactory.CreateCommand(levelId).SetCommand(_MESSAGE, playerId)
