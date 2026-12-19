# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Server.Interactions.WrenchInteraction')
_b1 = ModuleBinding('Content.Shared.BuildPermission')
_b2 = ModuleBinding('ArrisKit.Server.Sneak')

removeWithWrench = _b0.bind('removeWithWrench')
mayBuild = _b1.bind('mayBuild')
isShifting = _b2.bind('isShifting')
