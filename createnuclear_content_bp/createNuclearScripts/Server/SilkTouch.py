# -*- coding: utf-8 -*-

import random

from ..ArrisKit.Server.SilkTouch import SilkTouchDrops
from ..Shared import Ores
from .EventListen import listenServerEvent

KEEPS = (
    "createnuclear:deepslate_lead_ore",
    "createnuclear:deepslate_nitrate_ore",
    "createnuclear:deepslate_thorium_ore",
    "createnuclear:deepslate_uranium_ore",
    "createnuclear:enriching_campfire",
    "createnuclear:lead_ore",
    "createnuclear:nitrate_ore",
    "createnuclear:reinforced_glass",
    "createnuclear:thorium_ore",
    "createnuclear:uranium_ore",
)


def _isOwn(blockName):
    return blockName.startswith("createnuclear:")


def deployerDrops(drop):
    if drop.silkTouch:
        return [{"newItemName": drop.blockName, "newAuxValue": 0, "count": 1}]
    entry = Ores.ORES.get(drop.blockName)
    if entry is None or entry[3] != Ores.UNIFORM or drop.fortune <= 0:
        return None
    count = random.randint(entry[1], entry[2]) + Ores.uniformBonus(drop.fortune, entry[4], random.randint)
    return [{"newItemName": entry[0], "newAuxValue": 0, "count": count}]


def register(ctx):
    drops = SilkTouchDrops(_isOwn, KEEPS)
    listenServerEvent("ServerPlayerTryDestroyBlockEvent", drops.onTryDestroy)
    listenServerEvent("DestroyBlockEvent", drops.onDestroyed)
    if ctx.hasCapability("deployer_block_drops"):
        for blockName in KEEPS:
            ctx.ext.deployers.registerBlockDrops(blockName, deployerDrops)
