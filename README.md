# Healthcare Claims Cost Analysis & Forecasting

End-to-end healthcare claims cost analysis and forecasting using **SQL + Python** — cost by procedure, provider, and member cohort, monthly trends, top cost drivers, denial rates, and a 6-month monthly cost forecast.

> **Rebuilt December 2026 — the original repository was empty (no commits, no files). This is the first commit.**
>
> **All data is synthetic.** The claims in this project are generated locally by `src/generate_data.py` with a fixed seed. There is no real patient data, no PHI, and no real claims data. This is an educational/demo project. Do **not** use it for billing, reimbursement, or any real-world cost decisions.

## What it does

- **Generates** 23,096 synthetic claims (2023–2025) across 2,000 members, 8 providers, and 12 procedure codes, with built-in seasonality (winter months run higher) and ~4%/yr cost growth.
- **Cleans and validates** the data with pandas (duplicate IDs, negative amounts, paid > billed, unknown statuses all rejected), and builds features (cost bands, high-cost flag, paid ratio, denial flag).
- **Analyzes** with 6 SQL queries (`analysis/cost_analysis.sql`, SQLite/DuckDB-compatible, run offline via Python's `sqlite3`).
- **Forecasts** monthly total billed cost 6 months ahead, comparing two honest models — seasonal naive vs. trend + seasonality OLS — and picks the better one on a 6-month backtest.
- **Visualizes** the results as SVG charts.

## Measured results (synthetic data, seed 42)

Run on 2026-12-01 with `python main.py all`. Every number below comes from that run on the synthetic data — nothing here is a real-world result.

| Metric | Value |
|---|---|
| Synthetic claims (2023–2025) | 23,096 |
| Total billed | $15,618,182.96 |
| Total paid | $14,522,499.95 (paid ratio 92.98%) |
| Average monthly billed | $433,838 (range $251,808 – $618,577) |
| Average claims / month | 642 |
| Overall denial rate | 4.13% |
| Rows dropped by ETL validation | 0 |

**Top cost drivers (synthetic):**

| Procedure | Claims | Total billed | Avg claim |
|---|---|---|---|
| Total knee arthroplasty (27447) | 159 | $4,866,985.53 | $30,609.97 |
| CT abdomen/pelvis with contrast (74177) | 1,015 | $2,070,471.95 | $2,039.87 |
| MRI brain with contrast (70553) | 736 | $1,976,994.01 | $2,686.13 |
| Emergency department visit (99284) | 1,460 | $1,931,517.50 | $1,322.96 |
| Colonoscopy, diagnostic (45378) | 960 | $1,682,235.95 | $1,752.33 |

Knee arthroplasty is 31% of total billed from just 0.7% of claims — the classic high-cost / low-volume driver. Routine care dominates volume instead: office visits (5,399 claims) and metabolic panels (3,851) are the most frequent, at ~$200 and ~$104 average.

**Cost by member age band (synthetic):** 35–49 is the highest-spend cohort ($4.42M total, $2,274/member); 65+ has the highest average claim ($756) but the fewest members in the synthetic population.

**Forecast backtest — last 6 months held out (Jul–Dec 2025, synthetic):**

| Model | Backtest MAPE |
|---|---|
| Seasonal naive (same month last year) | 16.88% |
| Trend + seasonality OLS | **16.83%** |

The OLS model won by a hair and was used for the forecast. MAPE near 17% is not great — the synthetic monthly series is noisy (Poisson claim counts + lognormal amounts), and that noise is reported honestly rather than smoothed away.

**6-month forecast (Jan–Jun 2026, synthetic, trend + seasonality OLS):** $499,546 / $509,135 / $548,506 / $539,325 / $525,645 / $426,316. These are projections of the synthetic series only.

## Architecture

![Architecture](docs/architecture.svg)

## Project structure

```
├── main.py                     # CLI: generate | etl | analyze | forecast | visualize | all
├── src/
│   ├── generate_data.py        # Synthetic claims generator (seed 42, deterministic)
│   ├── etl.py                  # Validation, cleaning, feature building, monthly summary
│   ├── analysis.py             # Runs cost_analysis.sql via sqlite3, saves CSVs
│   ├── forecast.py             # Seasonal naive vs trend+seasonality OLS, 6-mo backtest
│   └── visualize.py            # SVG charts (matplotlib, Agg backend)
├── analysis/
│   └── cost_analysis.sql       # 6 queries: procedure, provider, cohort, trend, drivers, denials
├── data/
│   └── sample_claims_synthetic.csv   # 500-row synthetic sample (full file is generated, gitignored)
├── docs/
│   ├── architecture.svg
│   ├── chart_monthly_trend.svg
│   ├── chart_cost_by_procedure.svg
│   └── chart_forecast.svg
├── tests/                      # pytest: data gen, ETL, SQL, forecast
├── requirements.txt
├── LICENSE                     # MIT
└── .gitignore
```

## How to run

```bash
pip install -r requirements.txt
python main.py all          # full pipeline: generate -> etl -> analyze -> forecast -> visualize
python -m pytest tests/ -q  # 15 tests
```

Individual steps:

```bash
python main.py generate     # data/claims_synthetic.csv
python main.py etl          # output/claims_clean.csv, output/monthly_summary.csv
python main.py analyze      # output/cost_by_*.csv, output/monthly_trend.csv, ...
python main.py forecast     # output/forecast.json, output/forecast.csv
python main.py visualize    # output/chart_*.svg
```

## Tech stack

Python 3.10+ · pandas · NumPy · matplotlib (SVG output) · SQLite via `sqlite3` (standard library, no server) · pytest. No scikit-learn or statsmodels required — the forecast is plain NumPy least squares, so the project runs anywhere pandas does.

## Limitations

- **Synthetic data only.** Costs, volumes, denial rates, and the forecast describe a generated dataset, not any real payer, provider, or patient population. Nothing here validates against real claims.
- **Simple forecast.** Trend + month dummies and a seasonal-naive baseline only. No ARIMA, no exogenous drivers (no membership growth, contract changes, or policy effects), and backtest MAPE is ~17% — use it as a demo of the workflow, not a budgeting tool.
- **No PHI handling.** Because the data is synthetic, this project has no de-identification, access-control, or HIPAA considerations — a real claims project would need all of them.
- To use real data, replace `src/generate_data.py` with a loader for an actual (properly governed) claims extract; the ETL, SQL, and forecast steps work on any claims table with the same columns.

## License

MIT © Akanksha Ayindla, 2026.
