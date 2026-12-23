import pytest
from orchestrator_cli.multiplexers import current
from orchestrator_cli.multiplexers.herdr import HerdrMultiplexer
from orchestrator_cli.multiplexers.rex import RexMultiplexer
from rex_test_support import PANE


@pytest.mark.parametrize(
    "environment,herdr_is_installed,pane,multiplexer",
    [
        (
            {"HERDR_PANE_ID": "wW:p1", "REX_BLOCK": PANE},
            True,
            "wW:p1",
            HerdrMultiplexer,
        ),
        ({"REX_BLOCK": PANE}, True, PANE, RexMultiplexer),
        ({}, True, None, HerdrMultiplexer),
        ({}, False, None, RexMultiplexer),
    ],
)
def test_the_multiplexer_is_the_one_the_session_runs_in(
    monkeypatch, environment, herdr_is_installed, pane, multiplexer
):
    for variable in ("HERDR_PANE_ID", "REX_BLOCK"):
        monkeypatch.delenv(variable, raising=False)
    for variable, value in environment.items():
        monkeypatch.setenv(variable, value)
    found = "/bin/herdr" if herdr_is_installed else None
    monkeypatch.setattr(current.shutil, "which", lambda _: found)
    assert current.own_pane() == pane
    assert isinstance(current.current_multiplexer(), multiplexer)
