# -*- coding: utf-8 -*-

from ..QuModLibs.Server import levelId, serverApi
from ..Shared import Smelting
from .EventListen import listenServerEvent

compFactory = serverApi.GetEngineCompFactory()


def register(_ctx):
    listenServerEvent("FurnaceBurnFinishedServerEvent", _onSmelted)


def _onSmelted(args):
    gained = Smelting.storedExperience((args.get("itemDict") or {}).get("newItemName"))
    if gained <= 0:
        return
    pos = (int(args.get("posX", 0)), int(args.get("posY", 0)), int(args.get("posZ", 0)))
    dimensionId = args.get("dimensionId", 0)
    blockInfo = compFactory.CreateBlockInfo(levelId)
    data = blockInfo.GetBlockEntityData(dimensionId, pos)
    if not data or Smelting.STORED_XP_KEY not in data.keys():
        return
    stored = data[Smelting.STORED_XP_KEY]
    stored["__value__"] = int(stored["__value__"] or 0) + gained
    blockInfo.SetBlockEntityData(dimensionId, pos, data)
