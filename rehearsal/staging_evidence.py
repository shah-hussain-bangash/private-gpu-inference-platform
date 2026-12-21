"""Validate reported staging assertions; this is not independent environment acceptance."""
from platform_local.production_evidence import TABLES
from rehearsal.sqlite_restore_integrity import COMPARISON_SCOPE, MAX_ROWS, MAX_TABLES

IDENTITY_CHECKS = {
    "upstream_ready", "application_identity_served", "operator_identity_can_read_release",
    "anonymous_denied", "invalid_identity_denied", "application_release_denied", "operator_inference_denied",
}
RESTORE_CHECKS = {"integrity_ok", "foreign_keys_ok", "release_state_preserved"}
LOGICAL_FLAGS = {"schema_preserved", "logical_content_preserved", "sequences_preserved"}
LOGICAL_FIELDS = LOGICAL_FLAGS | {
    "tables_checked", "comparison_scope", "comparison_max_tables", "comparison_max_rows",
}


def require(value):
    if not value:
        raise ValueError("Invalid staging evidence record.")


def counter(value):
    require(type(value) is int and value >= 0)
    return value


def assess_staging(report: dict) -> tuple[bool, bool, str]:
    require(type(report.get("schema_version")) is int and report["schema_version"] == 1)
    identity, restore = report.get("identity"), report.get("restore")
    require(isinstance(identity, dict) and set(identity) == IDENTITY_CHECKS
            and all(type(value) is bool for value in identity.values()))
    require(isinstance(restore, dict) and RESTORE_CHECKS <= set(restore)
            and all(type(restore[key]) is bool for key in RESTORE_CHECKS)
            and {"generation", "table_counts"} <= set(restore))
    generation = restore["generation"]
    if generation is not None:
        counter(generation)
    counts = restore["table_counts"]
    require(isinstance(counts, dict) and set(TABLES) <= set(counts) and len(counts) <= MAX_TABLES)
    require(all(isinstance(name, str) and bool(name.strip()) for name in counts))
    for value in counts.values():
        counter(value)
    structural = (all(restore[key] for key in RESTORE_CHECKS) and generation is not None
                  and counts["release_state"] == 1 and counts["revisions"] > 0)
    present = LOGICAL_FIELDS.intersection(restore)
    if not present:
        return all(identity.values()), False, "Legacy structural SQLite receipt lacks required logical comparison evidence."
    require(present == LOGICAL_FIELDS and all(type(restore[key]) is bool for key in LOGICAL_FLAGS))
    require(restore["comparison_scope"] == COMPARISON_SCOPE)
    tables = counter(restore["tables_checked"])
    table_limit, row_limit = counter(restore["comparison_max_tables"]), counter(restore["comparison_max_rows"])
    require(1 <= table_limit <= MAX_TABLES and 1 <= row_limit <= MAX_ROWS)
    counts_consistent = len(counts) <= tables <= table_limit and sum(counts.values()) <= row_limit
    passed = structural and all(restore[key] for key in LOGICAL_FLAGS) and counts_consistent
    detail = ("Reported SQLite schema, typed visible rows and sequence comparison is consistent."
              if passed else "Reported SQLite restore failed or has inconsistent logical/state/count evidence.")
    return all(identity.values()), passed, detail
