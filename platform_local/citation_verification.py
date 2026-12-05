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


def _matching_facts(claim: Fact, evidence: Iterable[SourceFact]) -> list[SourceFact]:
    return [
        item for item in evidence
        if (item.fact.record_id, item.fact.field) == (claim.record_id, claim.field)
    ]


def resolve_citation(claim: Fact, evidence: Iterable[SourceFact]) -> str | None:
    """Resolve a claim only when one valid source label supports it without conflict."""
    matching = _matching_facts(claim, evidence)
    if {item.fact.value for item in matching} != {claim.value}:
        return None

    source_ids = {item.source_id for item in matching}
    if len(source_ids) != 1:
        return None

    source_id, = source_ids
    return source_id if SOURCE_LABEL.fullmatch(source_id) else None


def verify_citation(
    proposed_source: str | None, claim: Fact, evidence: Iterable[SourceFact]
) -> CitationStatus:
    """Accept only a source ID that supports the exact claim without unresolved conflicts."""
    if proposed_source is None or SOURCE_LABEL.fullmatch(proposed_source) is None:
        return "invalid_citation"

    matching = _matching_facts(claim, evidence)
    values = {item.fact.value for item in matching}
    if not values:
        return "missing_evidence"
    if len(values) > 1:
        return "conflicting_evidence"
    if any(item.source_id == proposed_source and item.fact == claim for item in matching):
        return "verified"
    return "unsupported_citation"
