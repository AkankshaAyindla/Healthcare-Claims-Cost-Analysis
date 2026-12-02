"""Tests for the ETL step."""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import etl, generate_data


def _small_df():
    return generate_data.generate_claims(seed=42).head(2000)


def test_validate_clean_data_has_no_problems():
    assert etl.validate(_small_df()) == []


def test_validate_catches_negative_amount():
    df = _small_df()
    df.loc[df.index[0], "claim_amount"] = -5
    assert any("negative" in p for p in etl.validate(df))


def test_clean_adds_features_and_drops_bad_rows():
    df = _small_df()
    df.loc[df.index[0], "claim_amount"] = -5  # invalid row
    clean = etl.clean(df)
    assert len(clean) == len(df) - 1
    for col in ("claim_month", "claim_year", "paid_ratio",
                "is_high_cost", "cost_band", "is_denied"):
        assert col in clean.columns
    assert clean["claim_id"].is_unique


def test_monthly_summary_shape():
    monthly = etl.monthly_summary(etl.clean(_small_df()))
    assert {"claim_month", "n_claims", "total_billed", "total_paid",
            "avg_claim", "denial_rate"}.issubset(monthly.columns)
    assert (monthly["denial_rate"] >= 0).all()
    assert (monthly["denial_rate"] <= 1).all()
