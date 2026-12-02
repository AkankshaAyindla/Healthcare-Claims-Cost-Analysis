"""Monthly cost forecasting on synthetic claims data.

Two honest, simple models, both fitted on the monthly totals produced by
the ETL step (output/monthly_summary.csv):

1. Seasonal naive — next month's forecast = same month last year.
2. Trend + seasonality OLS — linear trend plus one dummy per calendar
   month (December as reference), fitted with NumPy least squares.

The model with the lower backtest MAPE (last 6 months held out) is used for
the 6-month forecast. Nothing here is ARIMA or a neural net, and no accuracy
is claimed beyond what the backtest on this synthetic series measures.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

HOLDOUT_MONTHS = 6
FORECAST_MONTHS = 6


def _design_matrix(months: pd.DatetimeIndex) -> np.ndarray:
    """[intercept, linear trend, month dummies Jan..Nov] (Dec = reference)."""
    t = np.arange(len(months), dtype=float)
    month = months.month.values
    dummies = np.column_stack([(month == m).astype(float) for m in range(1, 12)])
    return np.column_stack([np.ones(len(months)), t, dummies])


def seasonal_naive_forecast(history: pd.Series, horizon: int) -> np.ndarray:
    """Forecast = same calendar month one year earlier."""
    values = history.values
    out = []
    for h in range(1, horizon + 1):
        idx = len(values) - 12 + h - 1
        out.append(values[idx] if idx >= 0 else values[-1])
    return np.array(out, dtype=float)


def trend_seasonal_forecast(
    history: pd.Series, horizon: int
) -> tuple[np.ndarray, np.ndarray]:
    """Fit OLS trend+seasonality on history; forecast `horizon` months ahead."""
    X = _design_matrix(history.index)
    coef, *_ = np.linalg.lstsq(X, history.values, rcond=None)
    future_months = pd.date_range(
        history.index[-1] + pd.offsets.MonthBegin(1), periods=horizon, freq="MS"
    )
    X_future = _design_matrix(
        pd.DatetimeIndex(list(history.index) + list(future_months))
    )[-horizon:]
    return X_future @ coef, coef


def mape(actual: np.ndarray, predicted: np.ndarray) -> float:
    return float(np.mean(np.abs(actual - predicted) / np.abs(actual)) * 100)


def backtest(monthly: pd.DataFrame) -> dict:
    """Hold out the last 6 months; score both models on them."""
    series = monthly.set_index("claim_month")["total_billed"].sort_index()
    train, test = series.iloc[:-HOLDOUT_MONTHS], series.iloc[-HOLDOUT_MONTHS:]

    naive_pred = seasonal_naive_forecast(train, HOLDOUT_MONTHS)
    ols_pred, _ = trend_seasonal_forecast(train, HOLDOUT_MONTHS)

    return {
        "holdout_months": [d.strftime("%Y-%m") for d in test.index],
        "actual": [round(float(v), 2) for v in test.values],
        "seasonal_naive_pred": [round(float(v), 2) for v in naive_pred],
        "trend_seasonal_pred": [round(float(v), 2) for v in ols_pred],
        "seasonal_naive_mape_pct": round(mape(test.values, naive_pred), 2),
        "trend_seasonal_mape_pct": round(mape(test.values, ols_pred), 2),
    }


def forecast(monthly: pd.DataFrame) -> dict:
    """Backtest, pick the better model, forecast the next 6 months."""
    series = monthly.set_index("claim_month")["total_billed"].sort_index()
    bt = backtest(monthly)
    use_ols = bt["trend_seasonal_mape_pct"] <= bt["seasonal_naive_mape_pct"]
    model = "trend+seasonality OLS" if use_ols else "seasonal naive"
    if use_ols:
        preds, _ = trend_seasonal_forecast(series, FORECAST_MONTHS)
    else:
        preds = seasonal_naive_forecast(series, FORECAST_MONTHS)
    future_months = pd.date_range(
        series.index[-1] + pd.offsets.MonthBegin(1),
        periods=FORECAST_MONTHS,
        freq="MS",
    )
    return {
        "model": model,
        "backtest": bt,
        "forecast_months": [d.strftime("%Y-%m") for d in future_months],
        "forecast_total_billed": [round(float(v), 2) for v in preds],
        "last_actual_month": series.index[-1].strftime("%Y-%m"),
        "last_actual_total_billed": round(float(series.iloc[-1]), 2),
    }


def run(monthly_path: Path, out_dir: Path) -> dict:
    monthly = pd.read_csv(monthly_path, parse_dates=["claim_month"])
    result = forecast(monthly)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "forecast.json").write_text(json.dumps(result, indent=2))
    forecast_df = pd.DataFrame(
        {
            "claim_month": result["forecast_months"],
            "forecast_total_billed": result["forecast_total_billed"],
            "model": result["model"],
        }
    )
    forecast_df.to_csv(out_dir / "forecast.csv", index=False)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Forecast monthly claim costs.")
    parser.add_argument("--monthly", type=Path,
                        default=Path("output/monthly_summary.csv"))
    parser.add_argument("--out-dir", type=Path, default=Path("output"))
    args = parser.parse_args()
    result = run(args.monthly, args.out_dir)
    bt = result["backtest"]
    print(f"Backtest MAPE (last {HOLDOUT_MONTHS} months, synthetic data): "
          f"seasonal naive {bt['seasonal_naive_mape_pct']}%, "
          f"trend+seasonality OLS {bt['trend_seasonal_mape_pct']}%")
    print(f"Selected model: {result['model']}")
    for m, v in zip(result["forecast_months"], result["forecast_total_billed"]):
        print(f"  {m}: forecast ${v:,.2f}")


if __name__ == "__main__":
    main()
