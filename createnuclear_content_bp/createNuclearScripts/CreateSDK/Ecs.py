# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Api.ExtensionApi')

Component = _b0.bind('Component')
Field = _b0.bind('Field')
System = _b0.bind('System')
Behaviour = _b0.bind('Behaviour')
World = _b0.bind('World')
registerSystem = _b0.bind('registerSystem')
registerComponent = _b0.bind('registerComponent')
