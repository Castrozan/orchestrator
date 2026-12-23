from unittest.mock import Mock

from hypothesis import given
from hypothesis import strategies as st
from orchestrator_cli.releases.released_sessions import (
    SessionIdentity,
    is_same_session,
)
from orchestrator_cli.multiplexers.port import (
    STATUS_CHANGED,
    AgentPane,
    Pane,
    PaneEvent,
)
from orchestrator_cli.watch.workspace_watch import WatchConfiguration, WorkspaceWatch
from release_test_support import RELEASED_PANE, records


def test_what_a_released_session_files_is_refused_and_never_reaches_the_orchestrator(
    scenario,
):
    assert scenario.file_heartbeat(state="working") == 0
    assert scenario.handover() == 0
    scenario.notifications.clear()
    scenario.errors()
    assert scenario.file_heartbeat() == 1
    assert scenario.file_card() == 1
    refusals = scenario.errors()
    assert refusals.count("released this session to Lucas") == 2
    assert "Tell Lucas in your pane" in refusals
    assert scenario.notifications == [] and records(scenario.cards) == []
    assert [report["state"] for report in records(scenario.reports)] == ["handed-over"]
    assert "worker-session" not in scenario.round_output()


def test_a_release_follows_the_session_into_another_pane(scenario, live_panes):
    live_panes[RELEASED_PANE] = Pane(RELEASED_PANE, "conversation-1")
    assert scenario.handover() == 0
    live_panes["wL:p4"] = Pane("wL:p4", "conversation-1")
    scenario.monkeypatch.setenv("HERDR_PANE_ID", "wL:p4")
    assert scenario.file_heartbeat() == 1
    assert "released this session" in scenario.errors()


def test_another_session_still_files_while_a_release_stands(scenario, live_panes):
    assert scenario.handover() == 0
    scenario.notifications.clear()
    scenario.monkeypatch.setenv("HERDR_PANE_ID", "wW:p7")
    for pane in (None, Pane("wW:p7", None)):
        live_panes["wW:p7"] = pane
        assert scenario.file_heartbeat() == 0
        assert scenario.file_card() == 0
    assert len(scenario.notifications) == 3 and len(records(scenario.cards)) == 2


def blocked_event(pane):
    return PaneEvent(STATUS_CHANGED, pane, "blocked")


def started_watch(tmp_path, panes):
    feed = Mock(agent_panes=lambda: [AgentPane(pane, "idle") for pane in panes])
    followed = frozenset({RELEASED_PANE, "wW:p2"})
    watch = WorkspaceWatch(
        WatchConfiguration("wW", tmp_path, tmp_path, 15, followed, None),
        Mock(open_workspace_feed=lambda workspace: feed),
    )
    return watch, watch.start()


def test_a_released_session_prints_no_watch_event_and_no_timeout(scenario, tmp_path):
    watch, start_lines = started_watch(tmp_path, [RELEASED_PANE, "wW:p2"])
    assert start_lines == [] and set(watch.sessions) == {RELEASED_PANE, "wW:p2"}
    assert scenario.handover() == 0
    assert watch.line_from_event(blocked_event(RELEASED_PANE)) is None
    assert watch.line_from_event(blocked_event("wW:p2")) == "BLOCKED wW:p2"
    watch.timeout = -watch.timeout
    overdue = [line.split()[:2] for line in watch.check_timeouts()]
    assert overdue == [["TIMEOUT", "wW:p2"]]
    assert scenario.handover("--take-back") == 0
    assert watch.line_from_event(blocked_event(RELEASED_PANE)) == "BLOCKED worker-pane"
    assert len(watch.check_timeouts()) == 2


def test_a_released_pane_whose_agent_is_gone_is_not_announced_as_exited(
    scenario, tmp_path
):
    assert scenario.handover() == 0
    _, start_lines = started_watch(tmp_path, [])
    assert start_lines == ["EXITED wW:p2 no agent running when the watch started"]


identifiers = st.sampled_from(["a", "b", "c", "d"])
identities = st.builds(
    SessionIdentity,
    st.frozensets(identifiers, min_size=1),
    st.none() | identifiers,
)


@given(identities, identities)
def test_two_identities_are_one_session_when_they_share_a_pane_or_a_conversation(
    filer, released
):
    release = {
        "panes": sorted(released.panes),
        "session_identifier": released.session_identifier,
    }
    shares_conversation = (
        filer.session_identifier is not None
        and filer.session_identifier == released.session_identifier
    )
    assert is_same_session(filer, release) == (
        bool(filer.panes & released.panes) or shares_conversation
    )
