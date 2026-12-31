from __future__ import annotations

import os

from .port import Multiplexer
from .rex import RexMultiplexer

REX_PANE_VARIABLE = "REX_BLOCK"


def own_pane() -> str | None:
    return os.environ.get(REX_PANE_VARIABLE)


def current_multiplexer() -> Multiplexer:
    return RexMultiplexer()
