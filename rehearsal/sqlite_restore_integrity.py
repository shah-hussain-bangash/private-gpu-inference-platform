"""Compare declared SQLite schema, typed user-table rows and AUTOINCREMENT state.

Only isolated trusted copies are read. No row values or content digests are exported.
"""
import sqlite3

COMPARISON_SCOPE = "declared-schema-typed-visible-rows-and-autoincrement"
MAX_TABLES = 128
MAX_ROWS = 100_000


def identifier(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def schema(db: sqlite3.Connection) -> list:
    return db.execute(
        "SELECT type, name, tbl_name, sql FROM sqlite_schema "
        "WHERE name NOT GLOB 'sqlite_*' AND sql IS NOT NULL ORDER BY type, name"
    ).fetchall()


def same_rows(expected: sqlite3.Connection, restored: sqlite3.Connection, table: str) -> bool:
    quoted = identifier(table)
    columns = [column[0] for column in expected.execute(f"SELECT * FROM {quoted} LIMIT 0").description]
    expressions = ", ".join(f"typeof({identifier(name)}), {identifier(name)} COLLATE BINARY" for name in columns)
    statement = f"SELECT {expressions} FROM {quoted} ORDER BY {expressions}"
    before, after = expected.execute(statement), restored.execute(statement)
    while True:
        first, second = before.fetchmany(64), after.fetchmany(64)
        if first != second:
            return False
        if not first:
            return True


def compare_restore(expected: sqlite3.Connection, restored: sqlite3.Connection) -> dict:
    scope = {"comparison_scope": COMPARISON_SCOPE,
             "comparison_max_tables": MAX_TABLES, "comparison_max_rows": MAX_ROWS}
    original_schema, restored_schema = schema(expected), schema(restored)
    tables = [row[1] for row in original_schema if row[0] == "table"]
    restored_tables = [row[1] for row in restored_schema if row[0] == "table"]
    if max(len(tables), len(restored_tables)) > MAX_TABLES:
        raise ValueError("Restore comparison exceeds its table limit.")
    if original_schema != restored_schema:
        return {**scope, "schema_preserved": False, "logical_content_preserved": False,
                "sequences_preserved": False, "tables_checked": 0}
    totals = [0, 0]
    content_preserved = True
    for table in tables:
        counts = [db.execute(f"SELECT count(*) FROM {identifier(table)}").fetchone()[0]
                  for db in (expected, restored)]
        totals = [total + count for total, count in zip(totals, counts)]
        if max(totals) > MAX_ROWS:
            raise ValueError("Restore comparison exceeds its aggregate row limit.")
        if counts[0] != counts[1] or not same_rows(expected, restored, table):
            content_preserved = False
    sequence_present = [
        db.execute("SELECT count(*) FROM sqlite_schema WHERE type='table' AND name='sqlite_sequence'").fetchone()[0]
        for db in (expected, restored)
    ]
    sequences_preserved = sequence_present[0] == sequence_present[1]
    if sequences_preserved and sequence_present[0]:
        counts = [db.execute("SELECT count(*) FROM sqlite_sequence").fetchone()[0] for db in (expected, restored)]
        if max(total + count for total, count in zip(totals, counts)) > MAX_ROWS:
            raise ValueError("Restore comparison exceeds its aggregate row limit.")
        sequences_preserved = counts[0] == counts[1] and same_rows(expected, restored, "sqlite_sequence")
    return {**scope, "schema_preserved": True, "logical_content_preserved": content_preserved,
            "sequences_preserved": sequences_preserved, "tables_checked": len(tables)}
