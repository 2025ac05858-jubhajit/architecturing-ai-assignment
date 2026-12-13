"""DuckDB analytical warehouse views over SQLite silver/feature/plan tables."""

from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd

from src.settings import DUCKDB_PATH, SQLITE_PATH, ensure_output_dirs
from src.store.db import connect


def refresh_warehouse(sqlite_path: Path | None = None, duck_path: Path | None = None) -> dict:
    """Materialise OLAP tables from OLTP without the DuckDB sqlite extension (offline-safe)."""
    ensure_output_dirs()
    sqlite_path = sqlite_path or SQLITE_PATH
    duck_path = duck_path or DUCKDB_PATH
    oltp = connect(sqlite_path)
    frames = {
        "silver_employees": pd.read_sql_query("SELECT * FROM silver_employees", oltp),
        "quarantine": pd.read_sql_query("SELECT * FROM quarantine", oltp),
        "bronze_objects": pd.read_sql_query("SELECT * FROM bronze_objects", oltp),
        "feature_values": pd.read_sql_query("SELECT * FROM feature_values", oltp),
        "learning_plans": pd.read_sql_query("SELECT * FROM learning_plans", oltp),
        "timeline_versions": pd.read_sql_query("SELECT * FROM timeline_versions", oltp),
        "drift_alerts": pd.read_sql_query("SELECT * FROM drift_alerts", oltp),
    }
    oltp.close()

    con = duckdb.connect(str(duck_path))
    for name, frame in frames.items():
        con.register(f"tmp_{name}", frame)
        con.execute(f"CREATE OR REPLACE TABLE {name} AS SELECT * FROM tmp_{name}")
        con.unregister(f"tmp_{name}")
    con.execute(
        """
        CREATE OR REPLACE VIEW fact_quality AS
        SELECT
            (SELECT COUNT(*) FROM silver_employees) AS silver_employees,
            (SELECT COUNT(*) FROM quarantine) AS quarantined,
            (SELECT COUNT(*) FROM bronze_objects) AS bronze_objects,
            (SELECT COUNT(*) FROM learning_plans) AS plans
        """
    )
    con.execute(
        """
        CREATE OR REPLACE VIEW fact_capacity AS
        SELECT employee_id, feature_value AS weekly_hours, as_of_ts
        FROM feature_values
        WHERE feature_name = 'weekly_available_learning_hours'
        """
    )
    quality = con.execute("SELECT * FROM fact_quality").fetchdf().to_dict(orient="records")
    con.close()
    return quality[0] if quality else {}
