"""Score reviewed citation decisions locally and emit aggregate counts only."""

import argparse
import json
from collections import Counter
from pathlib import Path

from platform_local.citation_verification import Fact, SourceFact, SOURCE_LABEL, resolve_citation


LANGUAGES = ("en", "ar", "mixed")
METRICS = (
    "cases", "expected_source", "expected_review", "correct_citation",
    "wrong_citation", "supported_withheld", "unresolved_withheld",
    "unresolved_accepted", "routed_to_review",
)


def _object(value, keys):
    if not isinstance(value, dict) or value.keys() != set(keys):
        raise ValueError("Invalid manifest object.")
    return value


def _unique_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate manifest key.")
    return result


def _fact(value):
    row = _object(value, ("record_id", "field", "value"))
    if any(not isinstance(part, str) or not part.strip() for part in row.values()):
        raise ValueError("Fact fields must be nonempty strings.")
    return Fact(**row)


def _source_id(value):
    if not isinstance(value, str) or SOURCE_LABEL.fullmatch(value) is None:
        raise ValueError("Source IDs must use the citation label format.")
    return value


def _evaluate_case(case):
    row = _object(case, ("language", "claim", "evidence", "expected_source"))
    if row["language"] not in LANGUAGES or not isinstance(row["evidence"], list):
        raise ValueError("Invalid language or evidence list.")
    expected = row["expected_source"]
    if expected is not None:
        _source_id(expected)
    evidence = []
    for raw in row["evidence"]:
        item = _object(raw, ("source_id", "fact"))
        evidence.append(SourceFact(_source_id(item["source_id"]), _fact(item["fact"])))
    actual = resolve_citation(_fact(row["claim"]), evidence)
    return row["language"], {
        "cases": 1,
        "expected_source": int(expected is not None),
        "expected_review": int(expected is None),
        "correct_citation": int(expected is not None and actual == expected),
        "wrong_citation": int(expected is not None and actual is not None and actual != expected),
        "supported_withheld": int(expected is not None and actual is None),
        "unresolved_withheld": int(expected is None and actual is None),
        "unresolved_accepted": int(expected is None and actual is not None),
        "routed_to_review": int(actual is None),
    }


def evaluate(manifest):
    document = _object(manifest, ("schema_version", "cases"))
    if type(document["schema_version"]) is not int or document["schema_version"] != 1:
        raise ValueError("Unsupported manifest schema.")
    if not isinstance(document["cases"], list) or not document["cases"]:
        raise ValueError("Provide a nonempty cases list.")

    cohorts = {language: Counter(dict.fromkeys(METRICS, 0)) for language in LANGUAGES}
    overall = Counter(dict.fromkeys(METRICS, 0))
    for index, case in enumerate(document["cases"], start=1):
        try:
            language, counts = _evaluate_case(case)
        except ValueError as error:
            raise ValueError(f"Case {index}: {error}") from None
        cohorts[language].update(counts)
        overall.update(counts)

    return {
        "schema_version": 1,
        "mode": "reviewed-structured-citation",
        "overall": dict(overall),
        "by_language": {language: dict(counts) for language, counts in cohorts.items()},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    try:
        payload = args.manifest.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        parser.exit(2, "Unable to read the UTF-8 manifest.\n")
    try:
        report = evaluate(json.loads(payload, object_pairs_hook=_unique_object))
    except ValueError as error:
        parser.exit(2, f"Invalid citation manifest. {error}\n")
    print(json.dumps(report, indent=2))
    overall = report["overall"]
    return int(bool(overall["wrong_citation"] or overall["unresolved_accepted"]))


if __name__ == "__main__":
    raise SystemExit(main())
