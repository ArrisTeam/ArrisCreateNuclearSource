# -*- coding: utf-8 -*-

from ..CreateSDK.CasingCT import registerCasing
from ..CreateSDK.Log import diagnostic
from ..Shared import ConnectedTextures
from .Drops import normalizeAux
from .EventListen import listenServerEvent


def register(_ctx):
    listenServerEvent("DestroyBlockEvent", _onConnectedDestroyed)
    if not registerCasing:
        diagnostic("connected textures: main pack has no CasingCT.registerCasing, blocks stay unconnected")
        return
    for name in sorted(ConnectedTextures.BLOCKS):
        registerCasing(name)


def _onConnectedDestroyed(args):
    if args.get("fullName") in ConnectedTextures.BLOCKS:
        normalizeAux(args, ConnectedTextures.BLOCKS)
