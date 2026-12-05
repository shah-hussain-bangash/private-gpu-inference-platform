"""Check a model citation against application-supplied structured evidence."""

import re
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal


SOURCE_LABEL = re.compile(r"S[0-9]+")


@dataclass(frozen=True)
class Fact:
    """Canonical record ID, field and value from the application schema."""

    record_id: str
    field: str
    value: str


@dataclass(frozen=True)
class SourceFact:
    """A reviewed fact from a source in the current request's evidence set."""

    source_id: str
    fact: Fact


CitationStatus = Literal[
    "verified", "invalid_citation", "missing_evidence", "conflicting_evidence", "unsupported_citation"
]


def verify_citation(
    proposed_source: str | None, claim: Fact, evidence: Iterable[SourceFact]
) -> CitationStatus:
    """Accept only a source ID that supports the exact claim without unresolved conflicts."""
    if proposed_source is None or SOURCE_LABEL.fullmatch(proposed_source) is None:
        return "invalid_citation"

    matching = [
        item for item in evidence
        if (item.fact.record_id, item.fact.field) == (claim.record_id, claim.field)
    ]
    values = {item.fact.value for item in matching}
    if not values:
        return "missing_evidence"
    if len(values) > 1:
        return "conflicting_evidence"
    if any(item.source_id == proposed_source and item.fact == claim for item in matching):
        return "verified"
    return "unsupported_citation"
