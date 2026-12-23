from __future__ import annotations

import os
import shutil

from .herdr import HerdrMultiplexer
from .port import Multiplexer
from .rex import RexMultiplexer

HERDR_PANE_VARIABLE = "HERDR_PANE_ID"
REX_PANE_VARIABLE = "REX_BLOCK"


def own_pane() -> str | None:
    return os.environ.get(HERDR_PANE_VARIABLE) or os.environ.get(REX_PANE_VARIABLE)


def runs_in_rex() -> bool:
    if os.environ.get(HERDR_PANE_VARIABLE):
        return False
    return bool(os.environ.get(REX_PANE_VARIABLE)) or shutil.which("herdr") is None


def current_multiplexer() -> Multiplexer:
    return RexMultiplexer() if runs_in_rex() else HerdrMultiplexer()
