import json
import os
import subprocess
import sys

import pytest
from orchestration_test_support import heartbeat_text, valid_card_document
from session_message_test_support import brief

A2A = """\
import json
import sys

command, *arguments = sys.argv[1:]
if command == "whoami":
    print("Smoke")
elif command == "list":
    print(json.dumps({"smoke": {"name": "Smoke", "paneId": "test:smoke"}}))
elif command == "notify":
    with open("notifications.jsonl", "a", encoding="utf-8") as log:
        print(json.dumps(arguments), file=log)
else:
    sys.exit(1)
"""


@pytest.fixture
def run_packaged_orchestrator(monkeypatch, tmp_path):
    executable = os.environ.get("ORCHESTRATOR_UNDER_TEST")
    if executable is None:
        pytest.skip("set ORCHESTRATOR_UNDER_TEST to test the packaged CLI")
    a2a = tmp_path / "a2a"
    a2a.write_text(f"#!{sys.executable}\n{A2A}", encoding="utf-8")
    a2a.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("HERDR_PANE_ID", "test:smoke")
    monkeypatch.chdir(tmp_path)

    def run(*arguments, stdin=""):
        result = subprocess.run(
            [executable, *arguments],
            input=stdin,
            capture_output=True,
            text=True,
            timeout=10,
        )
        assert result.returncode == 0, result.stderr
        return result.stdout

    return run


def test_packaged_cli_sends_and_records_a_brief_heartbeat_and_decision(
    run_packaged_orchestrator, tmp_path
):
    run = run_packaged_orchestrator
    brief_path = tmp_path / "smoke.md"
    brief_path.write_text(brief(), encoding="utf-8")
    assert "indexed as Smoke-test-smoke" in run(
        "dispatch", "Smoke", "--brief", str(brief_path)
    )
    assert (
        run("heartbeat", "file", "--to", "Smoke", stdin=heartbeat_text()).strip()
        == "Smoke-test-smoke"
    )
    card = run(
        "decision", "file", "--to", "Smoke", stdin=json.dumps(valid_card_document())
    ).strip()

    assert "removing the patch from the overlay" in run("status", "--for", "Smoke")
    assert card in run("decision", "list", "--for", "Smoke")
    dispatch, decision = map(
        json.loads, (tmp_path / "notifications.jsonl").read_text().splitlines()
    )
    assert dispatch == [
        "Smoke",
        f"New task: read {brief_path} and carry it out. You plan the steps; its Contract says what to file and when.",
        "--sender",
        "Smoke",
    ]
    assert decision[0] == "Smoke" and card in decision[1]
