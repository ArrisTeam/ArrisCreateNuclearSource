# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Api.ServerApi.FanApi')

registerFireResistantItem = _b0.bind('registerFireResistantItem')
