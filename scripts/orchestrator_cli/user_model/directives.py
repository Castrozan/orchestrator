from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path

from ..document_fields import InvalidPeerDocument

DIRECTIVE_KINDS = ("Always", "Never", "Prefer")
FIELD_SEPARATOR = " · "
KEPT_IN = "kept in "
DIRECTIVE_LINE_PATTERN = re.compile(
    r"^- (?P<identifier>U-\d{3,}) · (?P<status>active|superseded by U-\d{3,}|kept in [^·]+?) · "
    r"(?P<recorded>\d{4}-\d{2}-\d{2}) · scope: (?P<scope>[^·]+?) · "
    r"(?P<kind>Always|Never|Prefer) (?P<rule>[^·]+?) · source: (?P<source>.+)$"
)


@dataclass(frozen=True)
class Directive:
    identifier: str
    status: str
    recorded: str
    scope: str
    kind: str
    rule: str
    source: str

    @property
    def active(self) -> bool:
        return self.status == "active"

    @property
    def in_force(self) -> bool:
        return self.active or self.status.startswith(KEPT_IN)

    @property
    def lost_its_home(self) -> bool:
        if not self.status.startswith(KEPT_IN):
            return False
        return not Path(self.status.removeprefix(KEPT_IN)).expanduser().exists()

    def line(self) -> str:
        return FIELD_SEPARATOR.join(
            [
                f"- {self.identifier}",
                self.status,
                self.recorded,
                f"scope: {self.scope}",
                f"{self.kind} {self.rule}",
                f"source: {self.source}",
            ]
        )


def default_user_model_path() -> Path:
    configured_path = os.environ.get("ORCHESTRATOR_USER_MODEL_PATH")
    if configured_path is not None:
        return Path(configured_path).expanduser()
    config_directory = Path(os.environ.get("XDG_CONFIG_HOME", "~/.config")).expanduser()
    return config_directory / "orchestrator" / "USER.md"


def parsed_directives(text: str) -> list[Directive]:
    return [
        Directive(**match.groupdict())
        for match in map(DIRECTIVE_LINE_PATTERN.match, text.splitlines())
        if match
    ]


def read_directives(path: Path) -> list[Directive]:
    if not path.is_file():
        raise InvalidPeerDocument(f"no user model at {path}")
    return parsed_directives(path.read_text(encoding="utf-8"))


def active_identifiers(path: Path) -> set[str]:
    return {
        directive.identifier for directive in read_directives(path) if directive.in_force
    }


def clean_field(value: str, description: str) -> str:
    cleaned = " ".join(value.split())
    if not cleaned or "·" in cleaned:
        raise InvalidPeerDocument(f"{description} must be nonempty and free of '·'")
    return cleaned


def next_identifier(directives: list[Directive]) -> str:
    numbers = [int(directive.identifier[2:]) for directive in directives]
    return f"U-{max(numbers, default=0) + 1:03d}"


def new_directive(
    directives: list[Directive], kind: str, scope: str, rule: str, source: str
) -> Directive:
    if kind not in DIRECTIVE_KINDS:
        raise InvalidPeerDocument(f"kind must be one of {', '.join(DIRECTIVE_KINDS)}")
    return Directive(
        identifier=next_identifier(directives),
        status="active",
        recorded=date.today().isoformat(),
        scope=clean_field(scope, "scope"),
        kind=kind,
        rule=clean_field(rule, "rule").rstrip("."),
        source=clean_field(source, "source"),
    )


def rewritten_text(text: str, changed: dict[str, Directive]) -> str:
    lines = []
    for line in text.rstrip("\n").splitlines():
        match = DIRECTIVE_LINE_PATTERN.match(line)
        identifier = match["identifier"] if match else None
        lines.append(changed[identifier].line() if identifier in changed else line)
    return "\n".join(lines) + "\n"


def append_directive(path: Path, directive_fields: dict) -> Directive:
    text = path.read_text(encoding="utf-8")
    added = new_directive(parsed_directives(text), **directive_fields)
    path.write_text(f"{rewritten_text(text, {})}{added.line()}\n", encoding="utf-8")
    return added


def identifiers_with_a_law(path: Path) -> set[str]:
    laws = path.with_name("LAWS.json")
    if not laws.is_file():
        return set()
    return {law["correction"] for law in json.loads(laws.read_text(encoding="utf-8"))}


def retired_directives(
    path: Path, directives: list[Directive], identifiers: list[str], status: str
) -> dict[str, Directive]:
    active = {each.identifier: each for each in directives if each.active}
    with_a_law = identifiers_with_a_law(path)
    for identifier in identifiers:
        if identifier not in active:
            raise InvalidPeerDocument(f"{identifier} is not an active directive")
        if identifier in with_a_law:
            raise InvalidPeerDocument(
                f"{identifier} carries a law in LAWS.json, which would stop refusing; "
                "a law ends only on the human's words"
            )
    return {each: replace(active[each], status=status) for each in identifiers}


def supersede_directives(
    path: Path, identifiers: list[str], directive_fields: dict
) -> Directive:
    text = path.read_text(encoding="utf-8")
    directives = parsed_directives(text)
    added = new_directive(directives, **directive_fields)
    retired = retired_directives(
        path, directives, identifiers, f"superseded by {added.identifier}"
    )
    path.write_text(
        f"{rewritten_text(text, retired)}{added.line()}\n", encoding="utf-8"
    )
    return added


def status_of_home(home: str, directives: list[Directive]) -> str:
    if any(each.identifier == home and each.active for each in directives):
        return f"superseded by {home}"
    path = Path(home).expanduser().resolve()
    if not path.is_file():
        raise InvalidPeerDocument(f"{home} is neither an active directive nor a file")
    if path.is_relative_to(Path.home()):
        return f"{KEPT_IN}~/{path.relative_to(Path.home())}"
    return f"{KEPT_IN}{path}"


def merge_directives(path: Path, identifiers: list[str], home: str) -> None:
    if home in identifiers:
        raise InvalidPeerDocument(f"{home} cannot merge into itself")
    text = path.read_text(encoding="utf-8")
    directives = parsed_directives(text)
    status = status_of_home(home, directives)
    retired = retired_directives(path, directives, identifiers, status)
    path.write_text(rewritten_text(text, retired), encoding="utf-8")
