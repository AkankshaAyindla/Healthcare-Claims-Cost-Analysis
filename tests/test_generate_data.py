"""Tests for the synthetic claims generator."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import generate_data


def test_deterministic_seed():
    a = generate_data.generate_claims(seed=7)
    b = generate_data.generate_claims(seed=7)
    assert a.equals(b)


def test_different_seed_differs():
    a = generate_data.generate_claims(seed=7)
    b = generate_data.generate_claims(seed=8)
    assert not a.equals(b)


def test_schema_and_ranges():
    df = generate_data.generate_claims(seed=42)
    expected = {
        "claim_id", "member_id", "provider_id", "provider_name",
        "procedure_code", "procedure_name", "diagnosis_category",
        "member_age_band", "member_sex", "service_date", "claim_amount",
        "paid_amount", "claim_status", "days_to_pay",
    }
    assert expected.issubset(df.columns)
    assert df["claim_id"].is_unique
    assert (df["claim_amount"] > 0).all()
    assert (df["paid_amount"] >= 0).all()
    assert (df["paid_amount"] <= df["claim_amount"] + 0.01).all()
    assert df["service_date"].min().year == 2023
    assert df["service_date"].max().year == 2025
    assert set(df["claim_status"].unique()) <= {"paid", "partial", "denied"}
    assert len(df) > 10_000  # ~3 years of daily claims
