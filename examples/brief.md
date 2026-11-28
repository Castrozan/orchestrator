# Check a repository's setup guide

## Goal

Find any missing prerequisite or broken command in the repository's setup guide.

## Context

The project maintainer wants evidence from a fresh checkout. Use the supplied review checkout and report findings to
the coordinator.

## Done when

- Each setup command has either a successful result or a reproducible failure in your report.

## Process

None: This is a one-off review of the guide against the current checkout.

## Constraints

Use local commands and a disposable environment. Escalate any step that needs credentials or changes a shared system.

## Workspace and worktree

Use the scratch checkout assigned by the coordinator.

## Lucas's words

> Check whether a new contributor can follow the setup guide.

## Contract

File decisions with `orchestrator decision file --to coordinator --card decision.json`.
Publish progress with `orchestrator heartbeat file --to coordinator < HEARTBEAT.md`.
