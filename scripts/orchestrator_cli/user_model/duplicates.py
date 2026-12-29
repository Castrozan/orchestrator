from __future__ import annotations

import json
import math
import re
import subprocess
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from .directives import Directive

CLOSE_ENOUGH = 0.27
SHOWN = 3
SHORTEST_WORD = 3
SHORTEST_SENTENCE = 30
SESSION_INSTRUCTIONS = "~/.claude/CLAUDE.md"
ENDINGS = ("ing", "ies", "es", "ed", "s")


@dataclass(frozen=True)
class Statement:
    name: str
    text: str
    shown: str


def stem(word: str) -> str:
    for ending in ENDINGS:
        if word.endswith(ending) and len(word) - len(ending) >= SHORTEST_WORD:
            return word.removesuffix(ending).rstrip("e")
    return word.rstrip("e")


def stems(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return {stem(word) for word in words if len(word) >= SHORTEST_WORD}


def repository_here() -> Path | None:
    completed = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True
    )
    return Path(completed.stdout.strip()) if completed.returncode == 0 else None


def stated_in_directives(directives: list[Directive]) -> list[Statement]:
    return [
        Statement(each.identifier, f"{each.scope} {each.rule}", each.line())
        for each in directives
        if each.in_force
    ]


def stated_in_instructions(path: Path) -> list[Statement]:
    if not path.is_file():
        return []
    sentences = re.split(r"\n\s*\n|(?<=\.)\s", path.read_text(encoding="utf-8"))
    return [
        Statement(path.name, sentence, f"- {path}: {' '.join(sentence.split())}")
        for sentence in sentences
        if len(sentence) >= SHORTEST_SENTENCE
    ]


def stated_in_behaviors(repository: Path) -> list[Statement]:
    found = []
    for path in sorted((repository / "behavior").glob("*.json")):
        try:
            does = json.loads(path.read_text(encoding="utf-8"))["does"]
        except (ValueError, KeyError, TypeError):
            continue
        text = f"{path.stem.replace('-', ' ')} {does}"
        found.append(Statement(path.stem, text, f"- {path}: {does}"))
    return found


def statements_in_force(directives: list[Directive]) -> list[Statement]:
    found = stated_in_directives(directives)
    found += stated_in_instructions(Path(SESSION_INSTRUCTIONS).expanduser())
    repository = repository_here()
    if repository is not None:
        found += stated_in_instructions(repository / "AGENTS.md")
        found += stated_in_behaviors(repository)
    return found


def closest_statements(
    scope: str, rule: str, directives: list[Directive]
) -> list[Statement]:
    statements = statements_in_force(directives)
    wanted = stems(f"{scope} {rule}")
    stated = [stems(statement.text) for statement in statements]
    seen = Counter(word for words in [wanted, *stated] for word in words)

    def weight(words: set[str]) -> float:
        return sum(math.log((len(stated) + 2) / (seen[word] + 0.5)) for word in words)

    def closeness(words: set[str]) -> float:
        whole = weight(wanted) * weight(words)
        return weight(wanted & words) / math.sqrt(whole) if whole > 0 else 0.0

    scored = [(closeness(words), each) for words, each in zip(stated, statements)]
    close = [pair for pair in scored if pair[0] >= CLOSE_ENOUGH]
    close.sort(key=lambda pair: -pair[0])
    return [statement for _, statement in close[:SHOWN]]
