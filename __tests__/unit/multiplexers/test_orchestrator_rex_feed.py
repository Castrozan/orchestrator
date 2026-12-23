import io
import json
import os
from unittest.mock import Mock

import pytest
from orchestrator_cli.multiplexers import rex_feed
from orchestrator_cli.multiplexers.port import (
    AGENT_EXITED,
    AGENT_STARTED,
    STATUS_CHANGED,
    AgentPane,
    MultiplexerUnavailable,
    PaneEvent,
)
from orchestrator_cli.multiplexers.rex import RexMultiplexer
from rex_test_support import PANE, SIBLING, program, terminal


def session_event(event_type, **payload):
    event = {"type": event_type, "payload": payload}
    return {"type": "session_event", "payload": {"event": event}}


def block_event(name, block_id=PANE, **detail):
    return session_event("block_event", block_id=block_id, name=name, payload=detail)


def reported(state, record_id="", application="claude-code"):
    record = {"state": state, "effective_app": application}
    return block_event("program_status_changed", id=record_id, record=record)


def removed(reason, *record_ids):
    return block_event("program_status_removed", ids=record_ids or [""], reason=reason)


class OpenFeed:
    def __init__(self, monkeypatch):
        read_end, self.write_end = os.pipe()
        stream = Mock(stdout=os.fdopen(read_end, "rb"))
        monkeypatch.setattr(rex_feed, "event_stream", lambda _: stream)
        self.send(session_event("client_connected"))
        self.feed = RexMultiplexer().open_workspace_feed("dotfiles")

    def send(self, *messages):
        lines = "".join(json.dumps(message) + "\n" for message in messages)
        os.write(self.write_end, lines.encode())

    def events_after(self, *messages):
        self.send(*messages)
        return self.feed.next_events(1)

    def close(self):
        self.feed.close()
        os.close(self.write_end)


@pytest.fixture
def opened(monkeypatch, rex):
    opened_feed = OpenFeed(monkeypatch)
    assert opened_feed.feed.next_events(0) == []
    yield opened_feed
    opened_feed.close()


def test_only_terminals_running_an_agent_are_listed(rex, opened):
    rex.blocks += [terminal(SIBLING), {"block_id": "block:web", "creator_name": "web"}]
    rex.block_answers[PANE, "program_status"] = program("working")
    rex.block_answers[SIBLING, "program_status"] = program("working", "vim")
    assert opened.feed.agent_panes() == [AgentPane(PANE, "working")]
    assert opened.events_after(reported("working")) == []


def test_an_agent_starts_changes_once_per_state_and_exits_once(opened):
    assert opened.events_after(
        block_event("title_changed", title="fix the pins"),
        reported("working"),
        reported("working"),
        reported("done"),
        removed("clear"),
        session_event("block_closed", block_id=PANE),
    ) == [
        PaneEvent(AGENT_STARTED, PANE),
        PaneEvent(STATUS_CHANGED, PANE, "working", "fix the pins"),
        PaneEvent(STATUS_CHANGED, PANE, "done", "fix the pins"),
        PaneEvent(AGENT_EXITED, PANE),
    ]


@pytest.mark.parametrize(
    "message",
    [
        reported("blocked", record_id="subagent"),
        reported("blocked", application="vim"),
        removed("reset"),
        removed("evicted"),
        removed("clear", "subagent"),
    ],
)
def test_reports_that_say_nothing_about_the_agent_are_ignored(opened, message):
    opened.events_after(reported("working"))
    assert opened.events_after(message) == []
    assert opened.events_after(reported("idle"))[0].kind == STATUS_CHANGED


def test_the_feed_ends_when_the_session_is_closed(opened):
    assert opened.events_after(reported("done"), {"type": "session_destroyed"})
    with pytest.raises(MultiplexerUnavailable, match="dotfiles was closed"):
        opened.feed.next_events(1)


def test_a_stream_that_ends_at_once_is_reported_and_released(monkeypatch):
    read_end, write_end = os.pipe()
    os.close(write_end)
    stream = Mock(stdout=os.fdopen(read_end, "rb"), stderr=io.BytesIO(b"no nope"))
    monkeypatch.setattr(rex_feed, "event_stream", lambda _: stream)
    with pytest.raises(MultiplexerUnavailable, match="stopped streaming.*no nope"):
        RexMultiplexer().open_workspace_feed("nope")
    stream.terminate.assert_called_once()
    assert stream.stdout.closed
