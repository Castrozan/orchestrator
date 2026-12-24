# Orchestrator

Coordinate agent sessions with written briefs, heartbeats, and decision cards.

An orchestrator gives each agent an outcome and asks for evidence when the work is done.
Agents keep progress in a heartbeat and file decisions that need someone else's authority.
The orchestrator reads one round view to see active work, open requests, and decisions.

## Install

Enable Nix flakes on x86-64 Linux or Apple Silicon macOS, then run:

```sh
nix run github:Castrozan/orchestrator -- --help
```

Use `nix shell github:Castrozan/orchestrator` to put the command on your shell's PATH.
For a persistent install, add `github:Castrozan/orchestrator` as the `orchestrator` input of your
flake. Import its Home Manager module where your flake inputs are in scope:

```nix
{
  imports = [ inputs.orchestrator.homeManagerModules.default ];
  programs.orchestrator.userModelPath = "~/.config/orchestrator/USER.md";
}
```

Set `userModelPath` if you keep directives in another location. The default is
`$XDG_CONFIG_HOME/orchestrator/USER.md`, or `~/.config/orchestrator/USER.md` when that variable
is unset. Local coordination records live under `$XDG_STATE_HOME` or `~/.local/state`.

## Coordinate a session

For live coordination, run your agents in a supported terminal multiplexer, Herdr or Rex, and install
the A2A client and service. Every command finds the multiplexer it runs in. Check that `a2a list`
shows both sessions. [Herdr](https://github.com/Castrozan/herdr) ·
[A2A client and service](https://github.com/Castrozan/.dotfiles/tree/main/agent-harness/agent-to-agent-communication)

From the orchestrator's session, adapt the [example brief](examples/brief.md) and use a target
from `a2a list`. Keep the brief headings as shown, and put the requester's exact words under
`Lucas's words`:

```sh
orchestrator dispatch worker --brief brief.md
orchestrator status
orchestrator round
```

From the worker session, adapt the [example heartbeat](examples/HEARTBEAT.md) to describe the
work and use the coordinator's peer name:

```sh
orchestrator heartbeat check < HEARTBEAT.md
orchestrator heartbeat file --to coordinator < HEARTBEAT.md
orchestrator decision file --to coordinator --card decision.json
```

Use `orchestrator decision file --help` for the JSON fields. A heartbeat reports work the
session can advance. A decision card records a specific choice, its consequences, and what
waits for an answer.

## Keep the human's session apart

Run these in the session the human talks to, with the orchestrator's `a2a` name:

```sh
orchestrator main attach coordinator
orchestrator ledger ask --for coordinator --words "Ship the billing change"
orchestrator round --for coordinator
```

Escalated cards then notify that session, and the orchestrator hands up results with `orchestrator main tell`.
Heartbeats and workspace events stay with the orchestrator. `orchestrator main detach` ends it.

## Agent skills

Load the [orchestrate skill](skills/orchestrate/SKILL.md) in your agent harness for guidance on
briefs, escalation, and handoff. Pair it with Wellput when you want the agent's own replies to
carry the context a reader needs. [Wellput installation](https://github.com/Castrozan/wellput#install)
