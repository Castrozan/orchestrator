from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path

from ..multiplexers.port import (
    AGENT_EXITED,
    AGENT_STARTED,
    STATUS_CHANGED,
    UNKNOWN_STATUS,
    Multiplexer,
    PaneEvent,
    WorkspaceFeed,
)
from ..record_store import all_records
from ..releases.released_sessions import released_panes
from .session_timeouts import (
    SessionRecords,
    WatchedSession,
    current_time,
    is_finished,
    session_deadline,
    session_records,
    timeout_line,
    waits_on_human,
)

REPORTED_STATUSES = frozenset({"blocked", "done", "idle"})


def event_line(event: PaneEvent) -> str | None:
    if event.kind == AGENT_STARTED:
        return f"STARTED {event.pane_id}"
    if event.kind == AGENT_EXITED:
        return f"EXITED {event.pane_id}"
    if event.status in REPORTED_STATUSES:
        return f"{event.status.upper()} {event.pane_id} {event.title}".rstrip()
    return None


@dataclass(frozen=True)
class WatchConfiguration:
    workspace: str
    heartbeat_directory: Path
    decision_directory: Path
    timeout_minutes: float
    followed_panes: frozenset[str]
    own_pane: str | None


class WorkspaceWatch:
    def __init__(self, configuration: WatchConfiguration, multiplexer: Multiplexer):
        self.configuration = configuration
        self.timeout = timedelta(minutes=configuration.timeout_minutes)
        self.multiplexer = multiplexer
        self.feed: WorkspaceFeed | None = None
        self.sessions: dict[str, WatchedSession] = {}
        self.next_check_at = current_time()

    def follows(self, pane_id: str | None) -> bool:
        followed = self.configuration.followed_panes
        return pane_id != self.configuration.own_pane and (
            not followed or pane_id in followed
        )

    def watch_pane(self, pane_id: str, status: str = UNKNOWN_STATUS) -> None:
        if pane_id in self.sessions or not self.follows(pane_id):
            return
        self.sessions[pane_id] = WatchedSession(pane_id, status, current_time())
        self.feed.follow(pane_id)

    def start(self) -> list[str]:
        self.feed = self.multiplexer.open_workspace_feed(self.configuration.workspace)
        for pane in self.feed.agent_panes():
            self.watch_pane(pane.pane_id, pane.status)
        followed = self.configuration.followed_panes - {self.configuration.own_pane}
        return [
            f"EXITED {pane_id} no agent running when the watch started"
            for pane_id in sorted(followed - set(self.sessions) - released_panes())
        ]

    def close(self) -> None:
        if self.feed is not None:
            self.feed.close()

    def observe(self, event: PaneEvent) -> None:
        if event.kind == AGENT_STARTED:
            self.watch_pane(event.pane_id)
        elif event.kind == AGENT_EXITED:
            self.sessions.pop(event.pane_id, None)
        elif event.kind == STATUS_CHANGED and event.pane_id in self.sessions:
            session = self.sessions[event.pane_id]
            session.status = event.status
            session.heard_at = current_time()

    def line_from_event(self, event: PaneEvent) -> str | None:
        if not self.follows(event.pane_id):
            return None
        self.observe(event)
        return None if event.pane_id in released_panes() else event_line(event)

    def current_records(self) -> SessionRecords:
        return session_records(
            all_records(self.configuration.heartbeat_directory),
            all_records(self.configuration.decision_directory),
        )

    def check_timeouts(self) -> list[str]:
        now = current_time()
        records = self.current_records()
        released = released_panes()
        pending = [
            session
            for session in self.sessions.values()
            if session.pane_id not in released
            and not is_finished(session, records)
            and not waits_on_human(session, records)
        ]
        overdue = [
            session
            for session in pending
            if session_deadline(session, records, self.timeout) <= now
        ]
        for session in overdue:
            session.reminded_at = now
        self.next_check_at = min(
            (session_deadline(session, records, self.timeout) for session in pending),
            default=now + self.timeout,
        )
        return [timeout_line(session, records, now) for session in overdue]

    def next_lines(self) -> list[str]:
        remaining = (self.next_check_at - current_time()).total_seconds()
        if remaining <= 0:
            return self.check_timeouts()
        wait_seconds = min(remaining, self.timeout.total_seconds())
        events = self.feed.next_events(wait_seconds)
        return list(filter(None, map(self.line_from_event, events)))
