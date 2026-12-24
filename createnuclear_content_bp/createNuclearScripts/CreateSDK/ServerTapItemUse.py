# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Server.InteractionHandlers.TapItemUse')

register = _b0.bind('register')
