from __future__ import annotations

from .port import (
    GONE_STATUS,
    UNKNOWN_STATUS,
    Multiplexer,
    MultiplexerUnavailable,
    Pane,
    WorkspaceFeed,
)
from .rex_api import (
    RexTargetNotFound,
    agent_application,
    agent_status_of,
    call_block,
    call_rex,
    root_record,
    run_rex,
    session_blocks,
)
from .rex_feed import RexWorkspaceFeed

RESUME_ARGUMENTS = frozenset({"--resume", "resume", "--session"})
PLACEHOLDER_COMMAND = "cat"


def resumed_session_identifier(record: dict) -> str | None:
    command = record.get("command") or []
    for argument, following in zip(command, command[1:]):
        if argument in RESUME_ARGUMENTS:
            return following
    return None


def chosen_session_identifier(resume_records: dict) -> str | None:
    records = resume_records.get("records") or []
    chosen = [record for record in records if record.get("chosen")]
    return next(filter(None, map(resumed_session_identifier, chosen or records)), None)


def placed_block(pane_id: str) -> tuple[dict, list[dict]]:
    blocks = session_blocks(pane_id)
    block = next(
        (
            each
            for each in blocks
            if each["block_id"] == pane_id and "window_id" in each
        ),
        None,
    )
    if block is None:
        raise MultiplexerUnavailable(f"{pane_id} is in no tab")
    window_id = block["window_id"]
    return block, [each for each in blocks if each.get("window_id") == window_id]


def move_block_into_new_window(pane_id: str, label: str) -> str:
    window = run_rex(
        *("window", "new", label, "-s", pane_id, "--focus=false"),
        *("--shell=none", "--json", "--", PLACEHOLDER_COMMAND),
    )
    (placeholder,) = window["block_ids"]
    try:
        call_rex(
            pane_id,
            "session.move_block",
            block_id=pane_id,
            anchor_block_id=placeholder,
        )
    finally:
        call_rex(placeholder, "block.close", block_id=placeholder)
    return window["window_id"]


class RexMultiplexer(Multiplexer):
    def live_pane(self, pane_id: str) -> Pane | None:
        try:
            resume_records = call_block(pane_id, pane_id, "program_resume_records")
        except MultiplexerUnavailable:
            return None
        return Pane(pane_id, chosen_session_identifier(resume_records))

    def agent_status(self, pane_id: str) -> str:
        try:
            record = root_record(call_block(pane_id, pane_id, "program_status"))
        except RexTargetNotFound:
            return GONE_STATUS
        except MultiplexerUnavailable:
            return UNKNOWN_STATUS
        return agent_status_of(record) if agent_application(record) else GONE_STATUS

    def move_pane_to_new_tab(self, pane_id: str, label: str) -> str:
        try:
            block, window_blocks = placed_block(pane_id)
            if len(window_blocks) > 1:
                return move_block_into_new_window(pane_id, label)
            window_id = block["window_id"]
            call_rex(
                pane_id,
                "session.set_window_label",
                window_id=window_id,
                label=label,
            )
            call_rex(pane_id, "session.focus_window", window_id=window_id)
            return window_id
        except MultiplexerUnavailable as failure:
            raise MultiplexerUnavailable(
                f"rex did not move {pane_id}: {failure}"
            ) from failure

    def open_workspace_feed(self, workspace: str) -> WorkspaceFeed:
        return RexWorkspaceFeed(workspace)
