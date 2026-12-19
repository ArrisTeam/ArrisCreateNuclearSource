# -*- coding: utf-8 -*-

import random

from ..CreateSDK.OreFortune import FORTUNE, ORE_DROPS, fortuneLevel
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import Ores
from .EventListen import listenServerEvent

compFactory = serverApi.GetEngineCompFactory()
_CARRIED = serverApi.GetMinecraftEnum().ItemPosType.CARRIED


def register(_ctx):
    for oreName, entry in Ores.ORES.items():
        if entry[3] == Ores.ORE_DROPS:
            ORE_DROPS[oreName] = entry[0]
    listenServerEvent("DestroyBlockEvent", _onDestroyBlock)


def _onDestroyBlock(args):
    oreName = args.get("fullName")
    if oreName not in Ores.ORES:
        return
    playerId = args.get("playerId")
    itemComp = compFactory.CreateItem(levelId)
    dropped = [itemComp.GetDroppedItem(entityId) for entityId in args.get("dropEntityIds") or ()]
    center = (args["x"] + 0.5, args["y"] + 0.5, args["z"] + 0.5)
    level = fortuneLevel(compFactory.CreateItem(playerId).GetPlayerItem(_CARRIED, 0, True), FORTUNE)
    extra = Ores.uniformExtra(oreName, dropped, level, random.randint)
    if extra > 0:
        from .Drops import popResource

        popResource({"newItemName": Ores.ORES[oreName][0], "newAuxValue": 0, "count": extra}, args.get("dimensionId", 0),
                    (args["x"], args["y"], args["z"]))
    experience = Ores.experienceFor(oreName, dropped, random.randint)
    if experience > 0 and playerId:
        compFactory.CreateExp(playerId).CreateExperienceOrb(experience, center, False)
