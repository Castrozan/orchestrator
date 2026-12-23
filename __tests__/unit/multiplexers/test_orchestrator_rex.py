import pytest
from orchestrator_cli.multiplexers import rex_api
from orchestrator_cli.multiplexers.port import MultiplexerUnavailable, Pane
from orchestrator_cli.multiplexers.rex import RexMultiplexer
from rex_test_support import (
    NEW_WINDOW,
    OWN_WINDOW,
    PANE,
    PLACEHOLDER,
    SIBLING,
    program,
    terminal,
)


@pytest.mark.parametrize(
    "answer,exit_code,status",
    [
        (program("blocked"), 0, "blocked"),
        (program("a-state-rex-adds-later"), 0, "idle"),
        (program("working", application="vim"), 0, "gone"),
        ({"records": []}, 0, "gone"),
        ({}, rex_api.NOT_FOUND_EXIT_CODE, "gone"),
        ({}, 4, "unknown"),
    ],
)
def test_the_program_status_maps_to_one_pane_status(rex, answer, exit_code, status):
    rex.block_answers[PANE, "program_status"] = answer
    rex.exit_code_of["program_status"] = exit_code
    assert RexMultiplexer().agent_status(PANE) == status


def test_a_live_pane_carries_the_conversation_rex_would_resume(rex):
    rex.block_answers[PANE, "program_resume_records"] = {
        "records": [
            {"command": ["claude", "--resume", "older"]},
            {"chosen": True, "command": ["claude", "--resume", "conversation-1"]},
        ]
    }
    assert RexMultiplexer().live_pane(PANE) == Pane(PANE, "conversation-1")
    rex.exit_code_of["program_resume_records"] = rex_api.NOT_FOUND_EXIT_CODE
    assert RexMultiplexer().live_pane(PANE) is None


def test_a_pane_sharing_a_tab_moves_into_its_own_and_leaves_no_placeholder(rex):
    rex.blocks = [terminal(PANE), terminal(SIBLING)]
    assert RexMultiplexer().move_pane_to_new_tab(PANE, "voyager") == NEW_WINDOW
    assert rex.calls[1:] == [
        ("window new", "voyager"),
        ("session.move_block", {"block_id": PANE, "anchor_block_id": PLACEHOLDER}),
        ("block.close", {"block_id": PLACEHOLDER}),
    ]


def test_a_pane_alone_in_its_tab_is_labelled_where_it_is(rex):
    rex.blocks = [terminal(PANE), terminal(SIBLING, "window:other")]
    assert RexMultiplexer().move_pane_to_new_tab(PANE, "voyager") == OWN_WINDOW
    assert rex.names()[1:] == ["session.set_window_label", "session.focus_window"]


def test_a_refused_move_still_closes_the_placeholder_and_is_reported(rex):
    rex.blocks = [terminal(PANE), terminal(SIBLING)]
    rex.exit_code_of["session.move_block"] = 1
    with pytest.raises(MultiplexerUnavailable, match="session.move_block failed"):
        RexMultiplexer().move_pane_to_new_tab(PANE, "voyager")
    assert rex.names()[-1] == "block.close"
