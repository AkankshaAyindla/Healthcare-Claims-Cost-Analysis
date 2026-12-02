"""Tests for the forecasting step."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import etl, forecast, generate_data


def _monthly():
    df = etl.clean(generate_data.generate_claims(seed=42))
    return etl.monthly_summary(df)


def test_monthly_series_has_36_months():
    assert len(_monthly()) == 36


def test_backtest_returns_sane_mape():
    result = forecast.backtest(_monthly())
    assert 0 <= result["seasonal_naive_mape_pct"] < 100
    assert 0 <= result["trend_seasonal_mape_pct"] < 100
    assert len(result["actual"]) == 6


def test_forecast_produces_six_positive_months():
    result = forecast.forecast(_monthly())
    assert len(result["forecast_months"]) == 6
    assert len(result["forecast_total_billed"]) == 6
    assert all(v > 0 for v in result["forecast_total_billed"])
    assert result["model"] in ("trend+seasonality OLS", "seasonal naive")
    assert result["forecast_months"][0] == "2026-01"


def test_seasonal_naive_repeats_last_year():
    import pandas as pd

    series = _monthly().set_index("claim_month")["total_billed"]
    pred = forecast.seasonal_naive_forecast(series.iloc[:-6], 6)
    # First holdout month is 2025-07; same month last year is 2024-07 (index 18).
    assert abs(pred[0] - series.iloc[18]) < 0.01
