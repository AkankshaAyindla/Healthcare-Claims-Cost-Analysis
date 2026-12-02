"""Healthcare Claims Cost Analysis — CLI.

Usage:
    python main.py generate    # synthetic data -> data/claims_synthetic.csv
    python main.py etl         # clean + monthly summary -> output/
    python main.py analyze     # SQL queries -> output/*.csv
    python main.py forecast    # backtest + 6-month forecast -> output/
    python main.py visualize   # SVG charts -> output/
    python main.py all         # run everything in order
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from src import analysis, etl, forecast, generate_data, visualize  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Healthcare claims cost analysis (synthetic data only)."
    )
    parser.add_argument(
        "step",
        choices=["generate", "etl", "analyze", "forecast", "visualize", "all"],
        help="Pipeline step to run.",
    )
    parser.add_argument("--seed", type=int, default=generate_data.DEFAULT_SEED)
    args = parser.parse_args()

    data_csv = ROOT / "data" / "claims_synthetic.csv"
    out_dir = ROOT / "output"

    if args.step in ("generate", "all"):
        df = generate_data.generate_claims(seed=args.seed)
        data_csv.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(data_csv, index=False)
        print(f"generate: {len(df):,} synthetic claims -> {data_csv}")

    if args.step in ("etl", "all"):
        stats = etl.run(data_csv, out_dir)
        print(f"etl: {stats['rows_out']:,} rows kept, "
              f"total billed ${stats['total_billed']:,.2f}")

    if args.step in ("analyze", "all"):
        analysis.run(out_dir / "claims_clean.csv",
                     ROOT / "analysis" / "cost_analysis.sql", out_dir)

    if args.step in ("forecast", "all"):
        result = forecast.run(out_dir / "monthly_summary.csv", out_dir)
        bt = result["backtest"]
        print(f"forecast: model={result['model']}, "
              f"backtest MAPE naive={bt['seasonal_naive_mape_pct']}%, "
              f"OLS={bt['trend_seasonal_mape_pct']}%")

    if args.step in ("visualize", "all"):
        visualize.monthly_trend(out_dir / "monthly_summary.csv",
                                out_dir / "chart_monthly_trend.svg")
        visualize.cost_by_procedure(out_dir / "cost_by_procedure.csv",
                                    out_dir / "chart_cost_by_procedure.svg")
        visualize.forecast_vs_actual(out_dir / "monthly_summary.csv",
                                     out_dir / "forecast.json",
                                     out_dir / "chart_forecast.svg")

    print("Done.")


if __name__ == "__main__":
    main()
