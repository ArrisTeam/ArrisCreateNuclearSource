# -*- coding: utf-8 -*-

import time

from ..CreateSDK.BlueprintSwitch import REACTOR_BLUEPRINT_SCREEN
from ..Shared import Reactor, ReactorBlueprint
from .EventListen import listenClientEvent

SUPPRESS_SECONDS = 0.3
_suppressUntil = [0.0]


def _onBlockUse(args):
    if args.get("blockName") == Reactor.CONTROLLER:
        _suppressUntil[0] = time.time() + SUPPRESS_SECONDS


def _onItemTryUse(args):
    if (args.get("itemDict") or {}).get("newItemName") != ReactorBlueprint.BLUEPRINT:
        return
    if time.time() < _suppressUntil[0]:
        args["cancel"] = True


def register(_ctx):
    if REACTOR_BLUEPRINT_SCREEN:
        from ..CreateSDK.BlueprintMenu import setAccepted

        setAccepted(list(ReactorBlueprint.CODES.values()))
    listenClientEvent("ClientBlockUseEvent", _onBlockUse)
    listenClientEvent("ClientItemTryUseEvent", _onItemTryUse)


def registerConsumedUse(_ctx):
    from ..CreateSDK.ClientConsumedUse import register as registerConsumedBlock

    registerConsumedBlock(Reactor.CONTROLLER, intercept=False)
