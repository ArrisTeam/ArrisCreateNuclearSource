# -*- coding: utf-8 -*-

from ..Shared import CasingRegistration, ConnectedTextures
from .Drops import normalizeAux
from .EventListen import listenServerEvent


def register(ctx):
    listenServerEvent("DestroyBlockEvent", _onConnectedDestroyed)
    CasingRegistration.register(ctx)


def _onConnectedDestroyed(args):
    if args.get("fullName") in ConnectedTextures.BLOCKS:
        normalizeAux(args, ConnectedTextures.BLOCKS)
