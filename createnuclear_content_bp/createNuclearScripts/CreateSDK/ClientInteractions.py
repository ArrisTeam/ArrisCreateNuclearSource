# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Client.InteractionHandlers.ClientInteractionManager')
_b1 = ModuleBinding('Content.Client.SneakInput')

registerBlockUseInterceptor = _b0.bind('registerBlockUseInterceptor')
syncNow = _b1.bind('syncNow')
