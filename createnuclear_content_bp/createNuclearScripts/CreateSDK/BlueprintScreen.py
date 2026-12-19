# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Server.Interactions.ReactorBlueprintScreen')

configure = _b0.bind('configure')
openReactorBlueprintScreen = _b0.bind('openReactorBlueprintScreen')
