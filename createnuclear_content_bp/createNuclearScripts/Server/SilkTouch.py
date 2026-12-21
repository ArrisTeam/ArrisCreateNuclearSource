# -*- coding: utf-8 -*-

from ..ArrisKit.Server.SilkTouch import SilkTouchDrops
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


def register(_ctx):
    drops = SilkTouchDrops(_isOwn, KEEPS)
    listenServerEvent("ServerPlayerTryDestroyBlockEvent", drops.onTryDestroy)
    listenServerEvent("DestroyBlockEvent", drops.onDestroyed)
