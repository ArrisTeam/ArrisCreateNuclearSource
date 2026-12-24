# -*- coding: utf-8 -*-

import random

from ..CreateSDK.Log import diagnostic
from ..CreateSDK.OreFortune import FORTUNE, ORE_DROPS, fortuneLevel
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import Ores
from .EventListen import listenServerEvent

compFactory = serverApi.GetEngineCompFactory()
_CARRIED = serverApi.GetMinecraftEnum().ItemPosType.CARRIED


def register(ctx):
    for oreName, entry in Ores.ORES.items():
        if entry[3] == Ores.ORE_DROPS:
            ORE_DROPS[oreName] = entry[0]
    if ctx.hasCapability("machine_break_experience"):
        for oreName, (minimum, maximum) in Ores.EXPERIENCE.items():
            result = ctx.ext.registerMachineBreakExperience(oreName, minimum, maximum)
            if not (result or {}).get("ok"):
                diagnostic("machine break experience %s not registered: %s" % (oreName, (result or {}).get("error")))
    listenServerEvent("DestroyBlockEvent", _onDestroyBlock)


def _onDestroyBlock(args):
    oreName = args.get("fullName")
    if oreName not in Ores.ORES:
        return
    itemComp = compFactory.CreateItem(levelId)
    dropped = [itemComp.GetDroppedItem(entityId) for entityId in args.get("dropEntityIds") or ()]
    level = fortuneLevel(compFactory.CreateItem(args.get("playerId")).GetPlayerItem(_CARRIED, 0, True), FORTUNE)
    extra = Ores.uniformExtra(oreName, dropped, level, random.randint)
    if extra > 0:
        from .Drops import popResource

        popResource({"newItemName": Ores.ORES[oreName][0], "newAuxValue": 0, "count": extra}, args.get("dimensionId", 0),
                    (args["x"], args["y"], args["z"]))
