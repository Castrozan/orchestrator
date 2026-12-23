import pytest
from orchestration_test_support import notifications as notifications
from orchestrator_cli.multiplexers.herdr import HerdrMultiplexer


@pytest.fixture(autouse=True)
def isolated_state_home(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.delenv("REX_BLOCK", raising=False)


@pytest.fixture(autouse=True)
def live_panes(monkeypatch):
    panes = {}
    monkeypatch.setattr(
        HerdrMultiplexer, "live_pane", lambda _, pane_id: panes.get(pane_id)
    )
    return panes
