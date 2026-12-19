# -*- coding: utf-8 -*-

from ..CreateSDK.Log import diagnostic
from ..QuModLibs.Server import serverApi
from ..Shared import FanTypes, Radiation
from .Radiation import contaminate, hurt

compFactory = serverApi.GetEngineCompFactory()
_MOB = serverApi.GetMinecraftEnum().EntityType.Mob


def _report(what, typeId, result):
    if not (result or {}).get("ok") and (result or {}).get("error") != "overridden":
        diagnostic("fan type %s %s not registered: %s (owner %s)"
                   % (typeId, what, (result or {}).get("error"), (result or {}).get("owner")))


def register(ctx):
    fans = ctx.ext.fans
    for typeId, spec in sorted(FanTypes.TYPES.items()):
        _report("", typeId, fans.registerProcessingType(
            ownerModId=FanTypes.OWNER,
            processingTypeId=typeId,
            recipeTypeId=typeId,
            recipeLimits=FanTypes.LIMITS,
            priority=FanTypes.PRIORITY,
            catalysts=list(spec["catalysts"]),
            entityEffects=[dict(effect) for effect in spec["entityEffects"]],
        ))
        if ctx.hasCapability("fan_extension_catalysts"):
            for blockName, states in spec.get("stateCatalysts", ()):
                _report("catalyst " + blockName, typeId, fans.addCatalyst(typeId, blockName, states=dict(states)))
        if ctx.hasCapability("fan_transparent_blocks"):
            for blockName in spec.get("transparentBlocks", ()):
                _report("transparent " + blockName, typeId, fans.addTransparentBlock(blockName))
        if spec.get("radiation") and ctx.hasCapability("fan_entity_handlers"):
            _report("entity handler", typeId, fans.registerEntityHandler(typeId, _radiationHandler(spec["radiation"])))


def _radiationHandler(numbers):
    def handler(entityId, _entityType, _dimensionId, _ticks):
        if not (compFactory.CreateEngineType(entityId).GetEngineType() or 0) & _MOB:
            return
        contaminate(entityId, numbers["dose"], numbers["ticks"])
        hurt(entityId, numbers["damage"], Radiation.FAN_DAMAGE_TAG, resisted=False)

    return handler
