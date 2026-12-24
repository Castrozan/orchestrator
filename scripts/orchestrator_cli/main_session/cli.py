from __future__ import annotations

import argparse
import sys

from ..document_fields import InvalidPeerDocument, require_bounded_line
from ..peer_messenger import (
    PeerAddress,
    PeerMessageFailure,
    notify_peer,
    orchestrator_name,
    sender_name,
)
from .links import (
    link,
    live_session_name,
    main_session_of,
    orchestrators_of,
    unlink,
)

TELL_CHARACTERS = 600
TELL_ADVICE = "tell the main session the result, not the work"


def add_parser(subcommands) -> None:
    main = subcommands.add_parser(
        "main",
        help="keep the session the human talks to apart from the orchestrator: "
        "escalated cards and what you tell it reach it, machine events do not",
    )
    commands = main.add_subparsers(dest="main_command", required=True)
    attach = commands.add_parser(
        "attach", help="in the main session: become the one this orchestrator tells"
    )
    attach.add_argument("orchestrator", help="the orchestrator's a2a name")
    attach.set_defaults(handler=command_attach)
    detach = commands.add_parser(
        "detach", help="the orchestrator talks to the human itself again"
    )
    detach.add_argument("orchestrator")
    detach.set_defaults(handler=command_detach)
    tell = commands.add_parser(
        "tell",
        help="in the orchestrator: hand up a verified result, or an answer the "
        "main session asked for",
    )
    tell.add_argument("text", help=f"at most {TELL_CHARACTERS} characters")
    tell.set_defaults(handler=command_tell)
    show = commands.add_parser(
        "show", help="this session's main session, and the orchestrators it fronts"
    )
    show.set_defaults(handler=command_show)


def command_attach(arguments: argparse.Namespace) -> int:
    orchestrator = live_session_name(arguments.orchestrator)
    main_session = sender_name(None)
    link(orchestrator, main_session)
    notify_peer(
        PeerAddress(orchestrator),
        main_session,
        f"{main_session} is now your main session: Lucas talks to it, not to you. "
        "Escalated cards reach it by themselves; send it verified results and the "
        "answers it asks for with `orchestrator main tell`, and nothing else.",
    )
    print(f"{main_session} is the main session of {orchestrator}")
    return 0


def command_detach(arguments: argparse.Namespace) -> int:
    orchestrator = orchestrator_name(arguments.orchestrator)
    main_session = main_session_of(orchestrator)
    if main_session is None:
        raise InvalidPeerDocument(f"{orchestrator} has no main session")
    unlink(orchestrator)
    print(f"detached {orchestrator} from {main_session}")
    notify_peer(
        PeerAddress(orchestrator),
        sender_name(None),
        f"{main_session} is no longer your main session: Lucas talks to you directly.",
    )
    return 0


def command_tell(arguments: argparse.Namespace) -> int:
    orchestrator = sender_name(None)
    main_session = main_session_of(orchestrator)
    if main_session is None:
        raise InvalidPeerDocument("no main session is attached; tell Lucas here")
    text = " ".join(arguments.text.split())
    require_bounded_line("the text", text, TELL_CHARACTERS, TELL_ADVICE)
    notify_peer(main_session, orchestrator, text)
    print(f"told {main_session}")
    return 0


def command_show(arguments: argparse.Namespace) -> int:
    name = sender_name(None)
    print(f"main session: {main_session_of(name) or 'none, Lucas talks to you'}")
    print(f"orchestrators behind you: {', '.join(orchestrators_of(name)) or 'none'}")
    return 0


def command_main(arguments: argparse.Namespace) -> int:
    try:
        return arguments.handler(arguments)
    except (InvalidPeerDocument, PeerMessageFailure, OSError) as failure:
        print(f"orchestrator main: {failure}", file=sys.stderr)
        return 1
