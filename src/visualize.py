"""Charts as SVG (no PNG): monthly cost trend, cost by procedure,
and forecast vs actual. Reads the CSV/JSON outputs of the ETL and
forecast steps and writes SVGs to output/.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

plt.rcParams.update({"font.size": 10, "figure.dpi": 120})


def monthly_trend(monthly_path: Path, out_path: Path) -> None:
    monthly = pd.read_csv(monthly_path, parse_dates=["claim_month"])
    fig, ax = plt.subplots(figsize=(10, 4.5))
    ax.plot(monthly["claim_month"], monthly["total_billed"] / 1_000,
            marker="o", linewidth=1.8)
    ax.set_title("Monthly total billed (synthetic claims, $ thousands)")
    ax.set_xlabel("Month")
    ax.set_ylabel("Total billed ($k)")
    ax.grid(alpha=0.3)
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(out_path, format="svg")
    plt.close(fig)
    print(f"Wrote {out_path}")


def cost_by_procedure(by_proc_path: Path, out_path: Path) -> None:
    df = pd.read_csv(by_proc_path).head(8).sort_values("total_billed")
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.barh(df["procedure_name"], df["total_billed"] / 1_000)
    ax.set_title("Top procedures by total billed (synthetic, $ thousands)")
    ax.set_xlabel("Total billed ($k)")
    fig.tight_layout()
    fig.savefig(out_path, format="svg")
    plt.close(fig)
    print(f"Wrote {out_path}")


def forecast_vs_actual(monthly_path: Path, forecast_path: Path,
                       out_path: Path) -> None:
    monthly = pd.read_csv(monthly_path, parse_dates=["claim_month"])
    fc = json.loads(forecast_path.read_text())
    fc_months = pd.to_datetime(fc["forecast_months"])
    fc_values = fc["forecast_total_billed"]
    last_actual = monthly.iloc[-1]

    fig, ax = plt.subplots(figsize=(10, 4.5))
    ax.plot(monthly["claim_month"], monthly["total_billed"] / 1_000,
            marker="o", linewidth=1.8, label="Actual (synthetic)")
    ax.plot(
        [last_actual["claim_month"], *fc_months],
        [last_actual["total_billed"] / 1_000, *[v / 1_000 for v in fc_values]],
        marker="s", linestyle="--", linewidth=1.8,
        label=f"Forecast ({fc['model']})",
    )
    ax.set_title("Monthly cost: actual vs 6-month forecast (synthetic data)")
    ax.set_xlabel("Month")
    ax.set_ylabel("Total billed ($k)")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(out_path, format="svg")
    plt.close(fig)
    print(f"Wrote {out_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Render SVG charts.")
    parser.add_argument("--out-dir", type=Path, default=Path("output"))
    args = parser.parse_args()
    out_dir = args.out_dir
    monthly_trend(out_dir / "monthly_summary.csv",
                  out_dir / "chart_monthly_trend.svg")
    cost_by_procedure(out_dir / "cost_by_procedure.csv",
                      out_dir / "chart_cost_by_procedure.svg")
    forecast_vs_actual(out_dir / "monthly_summary.csv",
                       out_dir / "forecast.json",
                       out_dir / "chart_forecast.svg")


if __name__ == "__main__":
    main()
