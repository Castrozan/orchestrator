import json
import subprocess

from orchestrator_cli.multiplexers import rex_api

PANE = "block:worker"
SIBLING = "block:sibling"
PLACEHOLDER = "block:placeholder"
OWN_WINDOW = "window:own"
NEW_WINDOW = "window:new"


def terminal(block_id, window_id=OWN_WINDOW):
    return {
        "block_id": block_id,
        "creator_name": rex_api.TERMINAL_BLOCK_CREATOR,
        "window_id": window_id,
    }


def program(state, application="claude-code"):
    return {"records": [{"state": state, "effective_app": application}]}


class FakeRex:
    def __init__(self):
        self.blocks = [terminal(PANE)]
        self.block_answers = {}
        self.exit_code_of = {}
        self.calls = []

    def run(self, command, **_):
        arguments = command[len(rex_api.REX_COMMAND) :]
        if arguments[:2] == ["window", "new"]:
            self.calls.append(("window new", arguments[2]))
            answer = {"window_id": NEW_WINDOW, "block_ids": [PLACEHOLDER]}
            return subprocess.CompletedProcess(command, 0, json.dumps(answer), "")
        method, call = arguments[4], json.loads(arguments[5])
        name = call["method"] if method == "block.method" else method
        self.calls.append((name, call))
        exit_code = self.exit_code_of.get(name, 0)
        answer = {"blocks": self.blocks} if name == "session.list_blocks" else {}
        if method == "block.method":
            answer = self.block_answers.get((call["block_id"], name), {})
        failure = "" if exit_code == 0 else f"{name} failed"
        return subprocess.CompletedProcess(
            command, exit_code, json.dumps(answer), failure
        )

    def names(self):
        return [name for name, _ in self.calls]
