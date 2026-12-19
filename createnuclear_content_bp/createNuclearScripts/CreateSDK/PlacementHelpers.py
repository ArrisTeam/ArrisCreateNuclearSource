# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Server.PlacementHelpers.PlacementHelperRegistry')
_b1 = ModuleBinding('Content.Server.PlacementHelpers.IPlacementHelper')
_b2 = ModuleBinding('Content.Server.PlacementHelpers.PlacementOffset')
_b3 = ModuleBinding('Content.Shared.Base.Replaceable')

getRegistry = _b0.bind('getRegistry')
IPlacementHelper = _b1.bind('IPlacementHelper')
PlacementOffset = _b2.bind('PlacementOffset')
isReplaceableName = _b3.bind('isReplaceableName')
