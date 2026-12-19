# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Server.StatusEffects.StatusEffect')
_b1 = ModuleBinding('Content.Server.StatusEffects.StatusEffectManager')

StatusEffect = _b0.bind('StatusEffect')
registerEffect = _b1.bind('registerEffect')
addEffect = _b1.bind('addEffect')
removeEffect = _b1.bind('removeEffect')
getEffect = _b1.bind('getEffect')
