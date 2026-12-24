# -*- coding: utf-8 -*-

from ..CreateSDK.BlueprintSwitch import REACTOR_BLUEPRINT_SCREEN
from ..CreateSDK.Log import diagnostic
from ..CreateSDK.Wrench import isShifting
from ..Shared import ReactorBlueprint
from .EventListen import listenServerEvent

_open = []


def _onItemTryUse(args):
    if (args.get("itemDict") or {}).get("newItemName") != ReactorBlueprint.BLUEPRINT:
        return
    playerId = args.get("playerId")
    if _open and not isShifting(playerId):
        _open[0](playerId)


def register(_ctx):
    if not REACTOR_BLUEPRINT_SCREEN:
        diagnostic("reactor blueprint screen unavailable: main pack switch REACTOR_BLUEPRINT_SCREEN is off or missing")
        return
    from ..CreateSDK.BlueprintScreen import configure, openReactorBlueprintScreen

    configure(ReactorBlueprint.BLUEPRINT, list(ReactorBlueprint.CODES.values()), ReactorBlueprint.cellsOf,
              ReactorBlueprint.withCells, ReactorBlueprint.SCREEN_TITLE)
    _open[:] = [openReactorBlueprintScreen]
    listenServerEvent("ServerItemTryUseEvent", _onItemTryUse)


def registerTapUse(_ctx):
    from ..CreateSDK.ServerTapItemUse import register as registerTapItemUse

    registerTapItemUse(ReactorBlueprint.BLUEPRINT, _onItemTryUse)
