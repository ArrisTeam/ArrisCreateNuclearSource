# -*- coding: utf-8 -*-

from .ponder_createnuclear_reactor_t1 import TIMELINE as _reactor_t1
from .ponder_createnuclear_reactor_t2 import TIMELINE as _reactor_t2
from .ponder_createnuclear_reactor_t3 import TIMELINE as _reactor_t3
from .ponder_createnuclear_reactor_io_placement import TIMELINE as _reactor_io_placement

TIMELINES = {
    "reactor_t1": _reactor_t1,
    "reactor_t2": _reactor_t2,
    "reactor_t3": _reactor_t3,
    "reactor_io_placement": _reactor_io_placement,
}
