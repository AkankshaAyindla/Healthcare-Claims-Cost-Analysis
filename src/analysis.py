"""Run the SQL analysis queries (analysis/cost_analysis.sql) against the
cleaned claims using Python's built-in sqlite3 — no server, no DuckDB
install needed. Each query's result is saved as a CSV in output/.
"""

from __future__ import annotations

import argparse
import re
import sqlite3
from pathlib import Path

import pandas as pd

QUERY_NAMES = {
    "Q1": "cost_by_procedure",
    "Q2": "cost_by_provider",
    "Q3": "cost_by_age_band",
    "Q4": "monthly_trend",
    "Q5": "top_cost_drivers",
    "Q6": "denial_rate_by_procedure",
}


def split_queries(sql_text: str) -> list[tuple[str, str]]:
    """Split the .sql file on '-- Qn:' markers; returns (name, sql)."""
    parts = re.split(r"--\s*(Q\d+):", sql_text)
    # parts: [preamble, 'Q1', sql1, 'Q2', sql2, ...]
    queries = []
    for i in range(1, len(parts) - 1, 2):
        name, sql = parts[i].strip(), parts[i + 1]
        # Drop the rest of the "-- Qn: <title>" line, then strip comments.
        sql = sql.split("\n", 1)[1] if "\n" in sql else ""
        sql = re.sub(r"--[^\n]*\n", "\n", sql).strip()
        if sql:
            queries.append((name, sql))
    return queries


def run(clean_csv: Path, sql_path: Path, out_dir: Path) -> dict[str, Path]:
    df = pd.read_csv(clean_csv, parse_dates=["service_date"])
    conn = sqlite3.connect(":memory:")
    df.to_sql("claims", conn, index=False)
    sql_text = sql_path.read_text()
    out_dir.mkdir(parents=True, exist_ok=True)
    saved: dict[str, Path] = {}
    for name, sql in split_queries(sql_text):
        result = pd.read_sql_query(sql, conn)
        out_path = out_dir / f"{QUERY_NAMES.get(name, name.lower())}.csv"
        result.to_csv(out_path, index=False)
        saved[name] = out_path
        print(f"{name} ({QUERY_NAMES.get(name, name)}): "
              f"{len(result)} rows -> {out_path}")
    conn.close()
    return saved


def main() -> None:
    parser = argparse.ArgumentParser(description="Run SQL cost analysis.")
    parser.add_argument("--clean", type=Path, default=Path("output/claims_clean.csv"))
    parser.add_argument("--sql", type=Path, default=Path("analysis/cost_analysis.sql"))
    parser.add_argument("--out-dir", type=Path, default=Path("output"))
    args = parser.parse_args()
    run(args.clean, args.sql, args.out_dir)


if __name__ == "__main__":
    main()
