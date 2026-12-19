# -*- coding: utf-8 -*-

from ..CreateSDK.Log import diagnostic
from ..QuModLibs.Client import clientApi, levelId
from ..Shared import FanTypes


def _report(what, typeId, result):
    if not (result or {}).get("ok"):
        diagnostic("fan type %s %s not registered: %s" % (typeId, what, (result or {}).get("error")))


def _utf8(text):
    return text if isinstance(text, str) else text.encode("utf-8")


def register(ctx):
    fans = ctx.ext.fans
    game = clientApi.GetEngineCompFactory().CreateGame(levelId)
    for typeId, spec in sorted(FanTypes.TYPES.items()):
        if ctx.hasCapability("fan_type_visuals"):
            color1, color2 = spec["airColors"]
            _report("visuals", typeId, fans.registerTypeVisuals(
                typeId, airColor1=color1, airColor2=color2, airAlpha=1.0,
                airParticles=list(spec["airParticles"]), itemParticles=list(spec["itemParticles"]),
                catalystBlocks=list(spec["catalysts"])))
        if ctx.hasCapability("fan_jei_category"):
            _report("jei", typeId, fans.registerJeiCategory(
                typeId, typeId, title=_utf8(game.GetChinese(spec["jeiTitleKey"])), catalystItem=spec["jeiCatalyst"]))
