# -*- coding: utf-8 -*-

import math

from ..CreateSDK import Presence
from ..QuModLibs.Server import AllowCall, InjectHttpPlayerId, System as GameSystem, serverApi
from ..Shared import IrradiatedLand

_compFactory = serverApi.GetEngineCompFactory()
_INVENTORY = serverApi.GetMinecraftEnum().ItemPosType.INVENTORY
HOTBAR_SLOTS = 9


@AllowCall
@InjectHttpPlayerId
def CreateNuclearUseExtractor(playerId, slot):
    if not Presence.isReady("server"):
        return
    if not isinstance(slot, int) or isinstance(slot, bool) or not 0 <= slot < HOTBAR_SLOTS:
        return
    if _compFactory.CreateItem(playerId).GetSelectSlotId() == slot:
        _extract(playerId, slot)


def useByTap(args):
    _extract(args["playerId"], _compFactory.CreateItem(args["playerId"]).GetSelectSlotId())


def _extract(playerId, slot):
    itemComp = _compFactory.CreateItem(playerId)
    item = itemComp.GetPlayerItem(_INVENTORY, slot, True)
    if not item or item.get("newItemName") != IrradiatedLand.EXTRACTOR:
        return
    charge = int(item.get("newAuxValue") or 0)
    foot = _compFactory.CreatePos(playerId).GetFootPos()
    if charge >= IrradiatedLand.MAX_CHARGE or not foot:
        return
    from . import IrradiatedLand as ServerLand
    dimensionId = _compFactory.CreateDimension(playerId).GetEntityDimensionId()
    if not ServerLand.restore(dimensionId, tuple(int(math.floor(value)) for value in foot)):
        return
    charged = dict(item)
    charged.pop("itemName", None)
    charged.pop("auxValue", None)
    charged["newAuxValue"] = IrradiatedLand.addCharge(charge)
    charged["count"] = 1
    count = int(item.get("count") or 1)
    if count <= 1:
        itemComp.SetPlayerAllItems({(_INVENTORY, slot): charged})
        return
    item["count"] = count - 1
    itemComp.SetPlayerAllItems({(_INVENTORY, slot): item})
    if not itemComp.SpawnItemToPlayerInv(charged, playerId):
        GameSystem.CreateEngineItemEntity(charged, dimensionId, foot)
