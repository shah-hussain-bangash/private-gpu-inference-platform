"""Append-only operations migrations shared by SQLite and PostgreSQL."""

from collections.abc import Callable


def create_operations_tables(db, _columns):
    db.execute("""
        CREATE TABLE IF NOT EXISTS inference_observations (
            seq INTEGER PRIMARY KEY AUTOINCREMENT,
            captured REAL NOT NULL,
            request_id TEXT NOT NULL UNIQUE,
            revision TEXT,
            outcome TEXT NOT NULL,
            streaming INTEGER NOT NULL,
            duration_ms REAL NOT NULL,
            first_delta_ms REAL
        )
    """)
    db.execute("""
        CREATE INDEX IF NOT EXISTS inference_observations_time
        ON inference_observations(captured, seq)
    """)
    db.execute("""
        CREATE TABLE IF NOT EXISTS benchmark_reports (
            seq INTEGER PRIMARY KEY AUTOINCREMENT,
            id TEXT NOT NULL UNIQUE,
            captured REAL NOT NULL,
            report TEXT NOT NULL
        )
    """)


def add_workload_attribution(db, columns):
    if "workload" not in columns(db):
        db.execute("ALTER TABLE inference_observations ADD COLUMN workload TEXT")


def add_canary_measurements(db, columns):
    if "canary_generation" not in columns(db):
        db.execute("ALTER TABLE inference_observations ADD COLUMN canary_generation BIGINT")
    db.execute("""
        CREATE INDEX IF NOT EXISTS inference_canary_generation
        ON inference_observations(canary_generation) WHERE canary_generation IS NOT NULL
    """)


def add_cumulative_metrics(db, columns):
    db.execute("""CREATE TABLE IF NOT EXISTS service_metric_totals (
        metric TEXT NOT NULL, label TEXT NOT NULL, value DOUBLE PRECISION NOT NULL,
        PRIMARY KEY(metric, label)
    )""")


MIGRATIONS = (
    (1, create_operations_tables),
    (2, add_workload_attribution),
    (3, add_canary_measurements),
    (4, add_cumulative_metrics),
)


def migrate_operations(db, columns: Callable[..., set[str]]) -> None:
    """Apply missing migrations inside the caller's serialized transaction."""
    db.execute("CREATE TABLE IF NOT EXISTS operations_schema_migrations (version INTEGER PRIMARY KEY)")
    applied = [row["version"] for row in db.execute(
        "SELECT version FROM operations_schema_migrations ORDER BY version"
    )]
    supported = [version for version, _ in MIGRATIONS]
    if applied != supported[:len(applied)]:
        raise ValueError("Operations schema history is incompatible with this gateway revision.")
    for version, migrate in MIGRATIONS[len(applied):]:
        migrate(db, columns)
        db.execute("INSERT INTO operations_schema_migrations(version) VALUES (?)", (version,))
