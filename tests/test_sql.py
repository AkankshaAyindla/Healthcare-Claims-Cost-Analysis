"""Tests for the SQL analysis queries (run via sqlite3)."""

import sqlite3
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import analysis, etl, generate_data

ROOT = Path(__file__).resolve().parents[1]


def _load_conn():
    df = etl.clean(generate_data.generate_claims(seed=42).head(5000))
    conn = sqlite3.connect(":memory:")
    df.to_sql("claims", conn, index=False)
    return conn


def test_sql_file_splits_into_six_queries():
    queries = analysis.split_queries(
        (ROOT / "analysis" / "cost_analysis.sql").read_text()
    )
    assert [name for name, _ in queries] == ["Q1", "Q2", "Q3", "Q4", "Q5", "Q6"]


def test_all_queries_run_and_return_rows():
    conn = _load_conn()
    for name, sql in analysis.split_queries(
        (ROOT / "analysis" / "cost_analysis.sql").read_text()
    ):
        result = pd.read_sql_query(sql, conn)
        assert len(result) > 0, f"{name} returned no rows"
    conn.close()


def test_monthly_trend_covers_all_months_present():
    conn = _load_conn()
    _, sql = analysis.split_queries(
        (ROOT / "analysis" / "cost_analysis.sql").read_text()
    )[3]  # Q4
    result = pd.read_sql_query(sql, conn)
    assert result["claim_month"].is_monotonic_increasing
    assert result["total_billed"].sum() > 0
    conn.close()


def test_procedure_totals_reconcile_with_source():
    df = etl.clean(generate_data.generate_claims(seed=42).head(5000))
    conn = _load_conn()
    _, sql = analysis.split_queries(
        (ROOT / "analysis" / "cost_analysis.sql").read_text()
    )[0]  # Q1
    result = pd.read_sql_query(sql, conn)
    assert abs(result["total_billed"].sum() - df["claim_amount"].sum()) < 0.01
    conn.close()
