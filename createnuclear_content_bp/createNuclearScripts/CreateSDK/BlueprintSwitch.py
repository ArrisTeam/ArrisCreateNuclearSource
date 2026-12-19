# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('DolorScreens')

REACTOR_BLUEPRINT_SCREEN = _b0.bind('REACTOR_BLUEPRINT_SCREEN')
