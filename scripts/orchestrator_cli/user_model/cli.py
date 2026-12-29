from __future__ import annotations

import argparse
import sys
from collections.abc import Callable
from pathlib import Path

from ..document_fields import InvalidPeerDocument
from .directives import (
    DIRECTIVE_KINDS,
    append_directive,
    default_user_model_path,
    merge_directives,
    read_directives,
    supersede_directives,
)
from .duplicates import closest_statements
from .publication import UserModelPublicationFailure, published_change


def add_directive_arguments(command) -> None:
    command.add_argument("--kind", required=True, choices=DIRECTIVE_KINDS)
    command.add_argument("--scope", required=True, help="where the directive applies")
    command.add_argument("--rule", required=True, help="the rest of the sentence")
    command.add_argument(
        "--source", required=True, help="card id, or the human's words with a date"
    )


def add_parser(subcommands) -> None:
    user = subcommands.add_parser(
        "user", help="the lasting rules the human gave, in USER.md"
    )
    user.add_argument("--file", default=str(default_user_model_path()))
    commands = user.add_subparsers(dest="user_command", required=True)

    list_command = commands.add_parser("list", help="directives, active by default")
    list_command.add_argument("--all", action="store_true")
    list_command.set_defaults(handler=command_list)

    add_command = commands.add_parser("add", help="append a new active directive")
    add_directive_arguments(add_command)
    add_command.add_argument(
        "--beside",
        nargs="+",
        default=[],
        metavar="NAME",
        help="close rules you read that say something else",
    )
    add_command.set_defaults(handler=command_add)

    supersede_command = commands.add_parser(
        "supersede", help="replace directives with one, keeping the old as history"
    )
    supersede_command.add_argument("identifiers", nargs="+", metavar="ID")
    add_directive_arguments(supersede_command)
    supersede_command.set_defaults(handler=command_supersede)

    merge_command = commands.add_parser(
        "merge", help="retire directives another directive or a file already states"
    )
    merge_command.add_argument("identifiers", nargs="+", metavar="ID")
    merge_command.add_argument(
        "--into", required=True, help="an active directive, or the file that says it"
    )
    merge_command.set_defaults(handler=command_merge)


def directive_fields(arguments: argparse.Namespace) -> dict:
    return {
        "kind": arguments.kind,
        "scope": arguments.scope,
        "rule": arguments.rule,
        "source": arguments.source,
    }


def command_list(arguments: argparse.Namespace, user_model: Path) -> int:
    for directive in read_directives(user_model):
        if arguments.all or directive.active or directive.lost_its_home:
            print(directive.line())
    return 0


def persisted_change(user_model: Path, change: Callable[[], str]) -> str:
    if user_model.expanduser().resolve() != default_user_model_path().resolve():
        return change()
    return published_change(user_model.expanduser().resolve(), change)


def refuse_a_repeat(arguments: argparse.Namespace, user_model: Path) -> None:
    close = closest_statements(
        arguments.scope, arguments.rule, read_directives(user_model)
    )
    unread = [each for each in close if each.name not in arguments.beside]
    if not unread:
        return
    names = " ".join(dict.fromkeys(each.name for each in close))
    raise InvalidPeerDocument(
        "nothing was recorded, because these are close:\n"
        + "\n".join(each.shown for each in unread)
        + "\nIf one already says it, you are done. If the new words change or widen a "
        "directive, use `orchestrator user supersede ID`; if they change a file, edit "
        f"that file. If yours says something else, repeat with `--beside {names}`."
    )


def command_add(arguments: argparse.Namespace, user_model: Path) -> int:
    def add() -> str:
        refuse_a_repeat(arguments, user_model)
        return append_directive(user_model, directive_fields(arguments)).identifier

    print(persisted_change(user_model, add))
    return 0


def command_supersede(arguments: argparse.Namespace, user_model: Path) -> int:
    def supersede() -> str:
        return supersede_directives(
            user_model, arguments.identifiers, directive_fields(arguments)
        ).identifier

    print(persisted_change(user_model, supersede))
    return 0


def command_merge(arguments: argparse.Namespace, user_model: Path) -> int:
    def merge() -> str:
        merge_directives(user_model, arguments.identifiers, arguments.into)
        return " ".join(arguments.identifiers)

    print(persisted_change(user_model, merge))
    return 0


def command_user(arguments: argparse.Namespace) -> int:
    try:
        return arguments.handler(arguments, Path(arguments.file))
    except (InvalidPeerDocument, UserModelPublicationFailure) as failure:
        print(f"orchestrator user: {failure}", file=sys.stderr)
        return 1
