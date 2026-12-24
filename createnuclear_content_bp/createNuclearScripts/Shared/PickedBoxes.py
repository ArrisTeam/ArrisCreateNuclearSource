# -*- coding: utf-8 -*-

from .PickBoxTable import TABLE


def registerServer(_ctx):
    _register("server")


def registerClient(_ctx):
    _register("client")


def _register(side):
    from ..CreateSDK import PickBoxes

    registry = getattr(PickBoxes, side)
    for name, (keys, rows) in TABLE.items():
        if not registry.has(name):
            registry.register(name, PickBoxes.byStates(keys, rows))
