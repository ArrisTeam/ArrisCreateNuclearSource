# -*- coding: utf-8 -*-

from ..CreateSDK.CasingCT import LAYOUT_ID, registerCasing
from ..CreateSDK.Log import diagnostic
from .ConnectedTextures import BLOCKS, TABLE_LAYOUT


def register(_ctx):
    if LAYOUT_ID != TABLE_LAYOUT:
        diagnostic("connected textures: main pack uses casing table {}, blocks were generated from {}; they stay as they are".format(
            LAYOUT_ID, TABLE_LAYOUT))
        return
    for name in sorted(BLOCKS):
        registerCasing(name, layoutId=TABLE_LAYOUT)
