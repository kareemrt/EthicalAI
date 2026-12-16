"""Render a request letter from a right and the facts of one decision."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

from .rights import catalogue, clock_text, due_date

PLACEHOLDER = re.compile(r"\{(\w+)\}")


@dataclass
class Case:
    """The facts a person supplies. Everything else comes from the catalogue."""

    org: str
    decision: str                       # e.g. "declined my loan application"
    name: str = "[Your name]"
    contact: str = "[Your address / email]"
    decision_date: str = "[date of decision]"
    ref: str = ""                       # application or account number
    statement: str = ""                 # your point of view / why it is wrong
    sent: date = field(default_factory=date.today)


def fill(template: str, values: dict) -> str:
    """Substitute {key} placeholders. Unknown keys are left visible, not dropped."""
    return PLACEHOLDER.sub(lambda m: str(values.get(m.group(1), m.group(0))), template)


def render(right: dict, case: Case) -> str:
    clock = right["clock"]
    if clock["statutory"]:
        clock_sentence = f"You are required to respond within {clock['label']}."
    else:
        clock_sentence = f"Please respond within {clock_text(right)}."

    values = {
        "name": case.name,
        "contact": case.contact,
        "today": case.sent.strftime("%d %B %Y").lstrip("0"),
        "org": case.org,
        "subject": right["subject"],
        "ref_line": f" | Ref. {case.ref}" if case.ref else "",
        "decision_date": case.decision_date,
        "decision": case.decision.rstrip("."),
        "law": right["law"],
        "basis": right["basis"],
        "statement": f"\n\nMy point of view: {case.statement.strip()}" if case.statement else "",
        "asks": "\n".join(f"{i}. {ask}" for i, ask in enumerate(right["asks"], 1)),
        "clock_sentence": clock_sentence,
        "due": due_date(right, case.sent).strftime("%d %B %Y").lstrip("0"),
        "escalate": right["escalate"],
    }
    return fill(catalogue()["template"], values)
