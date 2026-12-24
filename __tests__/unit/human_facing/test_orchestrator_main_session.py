import io
import json
import sys

import pytest
from orchestration_test_support import file_card, heartbeat_text, valid_card_document

from orchestrator_cli import __main__ as orchestrator_main
from orchestrator_cli import peer_messenger

ORCHESTRATOR = "Mozart"
MAIN_SESSION = "Voyager"


@pytest.fixture
def speak_as(monkeypatch, tmp_path, notifications):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    answered_by_peers = peer_messenger.run_a2a

    def run(speaker, *arguments):
        monkeypatch.setattr(
            peer_messenger,
            "run_a2a",
            lambda command, *rest, host=None: (
                speaker
                if command == "whoami"
                else answered_by_peers(command, *rest, host=host)
            ),
        )
        monkeypatch.setattr(sys, "argv", ["orchestrator", *arguments])
        return orchestrator_main.main()

    return run


def filed_card(monkeypatch, tmp_path, capsys):
    directory = tmp_path / "state" / "orchestrator-decisions"
    _, identifier = file_card(monkeypatch, directory, capsys)
    path = directory / f"{identifier}.json"
    path.write_text(
        json.dumps({**json.loads(path.read_text()), "orchestrator": ORCHESTRATOR})
    )
    return identifier


def test_an_escalated_card_reaches_the_attached_main_session(
    speak_as, monkeypatch, tmp_path, capsys, notifications
):
    identifier = filed_card(monkeypatch, tmp_path, capsys)
    assert speak_as(MAIN_SESSION, "main", "attach", "mozart") == 0
    escalate = ("--reason", "no-directive", "--missing", "no patch rule")
    assert speak_as(ORCHESTRATOR, "decision", "escalate", identifier, *escalate) == 0
    target, sender, text = notifications[-1]
    assert (target, sender) == (MAIN_SESSION, ORCHESTRATOR)
    assert identifier in text
    assert f'round --for "{ORCHESTRATOR}"' in text


def test_words_given_to_the_main_session_open_the_orchestrators_ask(
    speak_as, capsys, notifications
):
    words = "Merge these two into one"
    assert (
        speak_as(MAIN_SESSION, "ledger", "ask", "--for", "mozart", "--words", words)
        == 0
    )
    target, sender, text = notifications[-1]
    assert (target, sender) == (ORCHESTRATOR, MAIN_SESSION)
    assert words in text
    capsys.readouterr()
    assert speak_as(MAIN_SESSION, "round", "--for", ORCHESTRATOR) == 0
    assert words in capsys.readouterr().out


def test_a_detached_orchestrator_no_longer_reaches_the_main_session(
    speak_as, capsys, notifications
):
    speak_as(MAIN_SESSION, "main", "attach", ORCHESTRATOR)
    assert speak_as(ORCHESTRATOR, "main", "tell", "one MR merged") == 0
    assert notifications[-1] == (MAIN_SESSION, ORCHESTRATOR, "one MR merged")
    assert speak_as(MAIN_SESSION, "main", "detach", ORCHESTRATOR) == 0
    assert speak_as(ORCHESTRATOR, "main", "tell", "another") == 1
    assert "no main session" in capsys.readouterr().err


def test_a_session_cannot_front_itself(speak_as, capsys):
    assert speak_as(ORCHESTRATOR, "main", "attach", ORCHESTRATOR) == 1
    assert "its own main session" in capsys.readouterr().err


def test_a_card_and_heartbeat_filed_to_a_tab_name_reach_the_orchestrators_round(
    speak_as, monkeypatch, capsys
):
    tab_name = "avatar"
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(valid_card_document())))
    speak_as("Angra", "decision", "file", "--to", tab_name)
    identifier = capsys.readouterr().out.split()[0]
    monkeypatch.setattr(sys, "stdin", io.StringIO(heartbeat_text()))
    assert speak_as("Angra", "heartbeat", "file", "--to", tab_name) == 0
    escalate = ("--reason", "no-directive", "--missing", "no patch rule")
    speak_as("Voyager", "decision", "escalate", identifier, *escalate)
    for spelling in (tab_name, "Voyager"):
        capsys.readouterr()
        assert speak_as(ORCHESTRATOR, "round", "--for", spelling) == 0
        shown = capsys.readouterr().out
        assert identifier in shown
        assert "run rebuild" in shown
