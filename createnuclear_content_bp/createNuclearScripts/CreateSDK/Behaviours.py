# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Shared.Behaviours')
_b1 = ModuleBinding('Content.Shared.Behaviours.IWrenchable')

FluidHandlerBehaviour = _b0.bind('FluidHandlerBehaviour')
WrenchableBehaviour = _b0.bind('WrenchableBehaviour')
WrenchResult = _b1.bind('WrenchResult')
