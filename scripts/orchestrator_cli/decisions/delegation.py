from __future__ import annotations

from ..document_fields import InvalidPeerDocument, optional_text_items

HUMAN_ONLY_REASONS = (
    "secret",
    "ril-verdict",
    "goal-launch",
    "herdr-server-activation",
    "outward-publication",
    "money",
    "data-loss",
)
QUOTE_THE_HUMAN = "if the human's own words release it, quote them with --human-said"


def validated_human_only(document: dict) -> list[str]:
    reasons = optional_text_items(document, "human_only")
    unknown = sorted(set(reasons) - set(HUMAN_ONLY_REASONS))
    if unknown:
        raise InvalidPeerDocument(
            f"human_only accepts {', '.join(HUMAN_ONLY_REASONS)}; got {', '.join(unknown)}"
        )
    return reasons


def human_only_grounds(card: dict) -> list[str]:
    grounds = list(card.get("human_only", []))
    if not card["reversible"]:
        grounds.append("irreversible")
    return grounds


def require_orchestrator_authority(
    card: dict,
    directive: str | None,
    active_directives: set[str],
    human_words: str | None,
) -> None:
    if directive and directive not in active_directives:
        raise InvalidPeerDocument(f"{directive} is not an active USER.md directive")
    if human_words:
        return
    grounds = human_only_grounds(card)
    if grounds:
        raise InvalidPeerDocument(
            f"decision {card['id']} is the human's: {', '.join(grounds)}; "
            f"{QUOTE_THE_HUMAN}"
        )
    if card["state"] != "open":
        raise InvalidPeerDocument(
            f"decision {card['id']} was escalated to the human; {QUOTE_THE_HUMAN}"
        )
    if not directive:
        raise InvalidPeerDocument(
            "an orchestrator decision must cite an active USER.md directive with "
            "--directive or quote the human's words with --human-said"
        )
