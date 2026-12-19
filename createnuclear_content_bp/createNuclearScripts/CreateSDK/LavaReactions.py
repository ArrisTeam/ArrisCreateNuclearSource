# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Server.Fluids.WorldLavaReactions')

registerLavaInteraction = _b0.bind('registerLavaInteraction')
