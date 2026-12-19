# -*- coding: utf-8 -*-

from ..CreateSDK.Placements import PlacementRulesMeta, RotatedPillarPlacement, SlabPlacement
from ..Shared import Palettes


def register(_ctx):
    for name in Palettes.PILLARS:
        PlacementRulesMeta("CreateNuclearPillarPlacement_" + name.split(":", 1)[1], (RotatedPillarPlacement,),
                           {"BLOCK_ID": name})
    for name in Palettes.SLABS:
        PlacementRulesMeta("CreateNuclearSlabPlacement_" + name.split(":", 1)[1], (SlabPlacement,), {"BLOCK_ID": name})
