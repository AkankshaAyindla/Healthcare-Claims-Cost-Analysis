"""Synthetic healthcare claims generator.

Generates a fully synthetic claims dataset (2023-2025) for analysis and
forecasting demos. No real patient data, no real claims, no PHI.
Deterministic: the same seed always produces the same file.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

DEFAULT_SEED = 42

# Synthetic procedure catalogue: (code, name, base cost USD, cost spread)
PROCEDURES = [
    ("99213", "Office visit, established patient", 180, 0.35),
    ("99284", "Emergency department visit", 1_150, 0.45),
    ("80053", "Comprehensive metabolic panel", 95, 0.30),
    ("36415", "Venipuncture / blood draw", 25, 0.25),
    ("93000", "Electrocardiogram (ECG)", 120, 0.30),
    ("70553", "MRI brain with contrast", 2_400, 0.35),
    ("74177", "CT abdomen/pelvis with contrast", 1_800, 0.35),
    ("70450", "CT head/brain without contrast", 950, 0.35),
    ("97110", "Physical therapy session", 110, 0.30),
    ("90837", "Psychotherapy session, 60 min", 160, 0.30),
    ("45378", "Colonoscopy, diagnostic", 1_600, 0.30),
    ("27447", "Total knee arthroplasty", 28_000, 0.25),
]

PROVIDERS = [
    ("P001", "Riverside General Hospital"),
    ("P002", "Lakeside Medical Center"),
    ("P003", "Northgate Clinic"),
    ("P004", "Summit Imaging Center"),
    ("P005", "Harborview Urgent Care"),
    ("P006", "Cedar Park Family Practice"),
    ("P007", "Metro Orthopedic Institute"),
    ("P008", "Valley Diagnostic Labs"),
]

DIAGNOSIS_CATEGORIES = [
    "Musculoskeletal",
    "Cardiovascular",
    "Respiratory",
    "Metabolic / Endocrine",
    "Mental Health",
    "Digestive",
    "Neurological",
    "Preventive / Screening",
]

AGE_BANDS = ["18-34", "35-49", "50-64", "65+"]

# Monthly seasonality multipliers (winter months run higher, summer lower).
SEASONALITY = np.array(
    [1.12, 1.08, 1.05, 1.00, 0.97, 0.94, 0.92, 0.93, 0.97, 1.02, 1.06, 1.10]
)
ANNUAL_TREND = 0.04  # ~4% cost growth per year, baked into the synthetic data


def generate_claims(
    n_members: int = 2_000,
    start: str = "2023-01-01",
    end: str = "2025-12-31",
    seed: int = DEFAULT_SEED,
) -> pd.DataFrame:
    """Generate synthetic claims. Returns a DataFrame of claim records."""
    rng = np.random.default_rng(seed)
    dates = pd.date_range(start, end, freq="D")
    n_days = len(dates)

    # Claims per day grows slightly over time (more members utilising care).
    base_daily = 20
    daily_rate = base_daily * (1 + ANNUAL_TREND * np.arange(n_days) / 365.0)
    counts = rng.poisson(daily_rate)
    total = int(counts.sum())

    service_dates = np.repeat(dates, counts)
    months = service_dates.month.values
    years = service_dates.year.values

    proc_idx = rng.choice(len(PROCEDURES), size=total, p=_procedure_weights())
    providers_idx = rng.choice(len(PROVIDERS), size=total)

    rows = []
    amounts = np.empty(total)
    for i, code_i in enumerate(proc_idx):
        _, _, base, spread = PROCEDURES[code_i]
        seasonal = SEASONALITY[months[i] - 1]
        trend = 1 + ANNUAL_TREND * (years[i] - 2023)
        amounts[i] = rng.lognormal(
            mean=np.log(base * seasonal * trend), sigma=spread
        )
    amounts = np.round(amounts, 2)

    # Paid amount: most claims paid in full, some partially, some denied.
    status_roll = rng.random(total)
    status = np.where(
        status_roll < 0.88, "paid", np.where(status_roll < 0.96, "partial", "denied")
    )
    paid_ratio = np.where(
        status == "paid",
        1.0,
        np.where(status == "partial", rng.uniform(0.3, 0.8, total), 0.0),
    )
    paid = np.round(amounts * paid_ratio, 2)
    days_to_pay = np.where(
        status == "denied",
        0,
        rng.integers(7, 60, total),
    )

    df = pd.DataFrame(
        {
            "claim_id": [f"CLM-{i + 1:07d}" for i in range(total)],
            "member_id": [
                f"MBR-{m:05d}" for m in rng.integers(1, n_members + 1, total)
            ],
            "provider_id": [PROVIDERS[p][0] for p in providers_idx],
            "provider_name": [PROVIDERS[p][1] for p in providers_idx],
            "procedure_code": [PROCEDURES[p][0] for p in proc_idx],
            "procedure_name": [PROCEDURES[p][1] for p in proc_idx],
            "diagnosis_category": rng.choice(DIAGNOSIS_CATEGORIES, size=total),
            "member_age_band": rng.choice(
                AGE_BANDS, size=total, p=[0.25, 0.30, 0.28, 0.17]
            ),
            "member_sex": rng.choice(["F", "M"], size=total, p=[0.52, 0.48]),
            "service_date": service_dates,
            "claim_amount": amounts,
            "paid_amount": paid,
            "claim_status": status,
            "days_to_pay": days_to_pay,
        }
    )
    return df.sort_values("service_date").reset_index(drop=True)


def _procedure_weights() -> np.ndarray:
    """Relative frequency of each procedure (routine care dominates)."""
    w = np.array([0.22, 0.06, 0.16, 0.14, 0.05, 0.03, 0.04, 0.03, 0.10, 0.07, 0.04, 0.006])
    return w / w.sum()


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic claims data.")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--members", type=int, default=2_000)
    parser.add_argument(
        "--out", type=Path, default=Path("data/claims_synthetic.csv")
    )
    parser.add_argument("--sample-rows", type=int, default=0,
                        help="Also write a small sample file with this many rows.")
    parser.add_argument("--sample-out", type=Path,
                        default=Path("data/sample_claims_synthetic.csv"))
    args = parser.parse_args()

    df = generate_claims(n_members=args.members, seed=args.seed)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.out, index=False)
    print(f"Wrote {len(df):,} synthetic claims to {args.out}")
    print(f"Total billed: ${df['claim_amount'].sum():,.2f}  "
          f"Total paid: ${df['paid_amount'].sum():,.2f}")
    if args.sample_rows > 0:
        df.head(args.sample_rows).to_csv(args.sample_out, index=False)
        print(f"Wrote {args.sample_rows}-row sample to {args.sample_out}")


if __name__ == "__main__":
    main()
