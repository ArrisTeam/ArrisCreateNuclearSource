# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Server.Placements.Server')
_b1 = ModuleBinding('Content.Server.Placements.PillarPlacement')
_b2 = ModuleBinding('Content.Server.Placements.SlabPlacement')
_b3 = ModuleBinding('Content.Server.Placements.SixFaceMechanica')

PlacementRulesMeta = _b0.bind('PlacementRulesMeta')
RotatedPillarPlacement = _b1.bind('RotatedPillarPlacement')
SlabPlacement = _b2.bind('SlabPlacement')
CreativeMotorPlacement = _b3.bind('CreativeMotorPlacement')
_preferredFacing = _b3.bind('_preferredFacing')
_lookingDirection = _b3.bind('_lookingDirection')
