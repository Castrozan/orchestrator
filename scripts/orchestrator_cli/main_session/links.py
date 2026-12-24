from __future__ import annotations

from pathlib import Path

from ..document_fields import InvalidPeerDocument, current_timestamp
from ..peer_messenger import PeerAddress, peer_record
from ..record_store import all_records, save_record, state_directory


def links_directory() -> Path:
    return state_directory("orchestrator-main-sessions")


def link_record_name(orchestrator: str) -> str:
    return f"main-of-{orchestrator.casefold().encode().hex()}"


def live_session_name(target: str) -> str:
    agent = peer_record(target)
    if agent is None:
        raise InvalidPeerDocument(f"a2a list shows no live session {target}")
    return agent.get("servant") or agent.get("name") or target


def link(orchestrator: str, main_session: str) -> None:
    if orchestrator.casefold() == main_session.casefold():
        raise InvalidPeerDocument("a session cannot be its own main session")
    record = {
        "orchestrator": orchestrator,
        "main_session": main_session,
        "linked_at": current_timestamp(),
    }
    save_record(links_directory(), link_record_name(orchestrator), record)


def unlink(orchestrator: str) -> None:
    (links_directory() / f"{link_record_name(orchestrator)}.json").unlink(
        missing_ok=True
    )


def main_session_of(orchestrator: str) -> PeerAddress | None:
    for record in all_records(links_directory()):
        if record["orchestrator"].casefold() == orchestrator.casefold():
            return PeerAddress(record["main_session"])
    return None


def orchestrators_of(main_session: str) -> list[str]:
    return sorted(
        record["orchestrator"]
        for record in all_records(links_directory())
        if record["main_session"].casefold() == main_session.casefold()
    )
