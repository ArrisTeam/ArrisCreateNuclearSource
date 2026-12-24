# -*- coding: utf-8 -*-

from ..CreateSDK.Copycats import addTranslucentMaterials, limitNamespaceMaterials
from . import IrradiatedLand
from .Ores import ORES

NAMES = tuple(sorted(ORES)) + (
    "createnuclear:autunite",
    "createnuclear:autunite_pillar",
    "createnuclear:cut_autunite",
    "createnuclear:cut_autunite_bricks",
    "createnuclear:layered_autunite",
    "createnuclear:polished_cut_autunite",
    "createnuclear:small_autunite_brick",
    "createnuclear:raw_lead_block",
    "createnuclear:raw_thorium_block",
    "createnuclear:raw_uranium_block",
    "createnuclear:lead_block",
    "createnuclear:steel_block",
    "createnuclear:thorium_block",
    "createnuclear:enriched_soul_soil",
    "createnuclear:reactor_cooler",
    "createnuclear:reinforced_glass",
)
TRANSLUCENT = ("createnuclear:reinforced_glass",)


def register(ctx):
    limitNamespaceMaterials("createnuclear", NAMES)
    addTranslucentMaterials(TRANSLUCENT)
    if ctx.hasCapability("biome_tints"):
        from ..CreateSDK.BiomeTints import addBiome

        addBiome(IrradiatedLand.BIOME, IrradiatedLand.GRASS, IrradiatedLand.FOLIAGE)
