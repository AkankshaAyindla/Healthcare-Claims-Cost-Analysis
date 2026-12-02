"""ETL: clean, validate and enrich synthetic claims data.

Reads data/claims_synthetic.csv, validates it, builds features, and writes
output/claims_clean.csv plus a monthly summary (output/monthly_summary.csv).
Pure pandas; no external services.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

REQUIRED_COLUMNS = [
    "claim_id",
    "member_id",
    "provider_id",
    "provider_name",
    "procedure_code",
    "procedure_name",
    "diagnosis_category",
    "member_age_band",
    "member_sex",
    "service_date",
    "claim_amount",
    "paid_amount",
    "claim_status",
    "days_to_pay",
]

VALID_STATUSES = {"paid", "partial", "denied"}


def validate(df: pd.DataFrame) -> list[str]:
    """Return a list of validation problems (empty = clean)."""
    problems: list[str] = []
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        problems.append(f"missing columns: {missing}")
        return problems
    if df["claim_id"].duplicated().any():
        problems.append("duplicate claim_id values")
    if (df["claim_amount"] < 0).any():
        problems.append("negative claim_amount values")
    if (df["paid_amount"] < 0).any():
        problems.append("negative paid_amount values")
    if (df["paid_amount"] > df["claim_amount"] + 0.01).any():
        problems.append("paid_amount exceeds claim_amount")
    if df["service_date"].isna().any():
        problems.append("missing service_date values")
    bad_status = set(df["claim_status"].dropna().unique()) - VALID_STATUSES
    if bad_status:
        problems.append(f"unknown claim_status values: {sorted(bad_status)}")
    return problems


def clean(df: pd.DataFrame) -> pd.DataFrame:
    """Validate, drop invalid rows, and add derived features."""
    df = df.copy()
    df["service_date"] = pd.to_datetime(df["service_date"], errors="coerce")
    df = df.dropna(subset=["service_date", "claim_amount", "claim_id"])
    df = df[df["claim_amount"] >= 0]
    df = df.drop_duplicates(subset=["claim_id"])
    df = df[df["claim_status"].isin(VALID_STATUSES)]

    df["claim_month"] = df["service_date"].dt.to_period("M").dt.to_timestamp()
    df["claim_year"] = df["service_date"].dt.year
    df["paid_ratio"] = (df["paid_amount"] / df["claim_amount"]).round(4)
    df["is_high_cost"] = df["claim_amount"] >= 1_000
    df["cost_band"] = pd.cut(
        df["claim_amount"],
        bins=[-0.01, 100, 500, 1_000, 5_000, float("inf")],
        labels=["<=100", "101-500", "501-1000", "1001-5000", ">5000"],
    ).astype(str)
    df["is_denied"] = (df["claim_status"] == "denied").astype(int)
    return df.sort_values(["service_date", "claim_id"]).reset_index(drop=True)


def monthly_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate cleaned claims to one row per month."""
    monthly = (
        df.groupby("claim_month")
        .agg(
            n_claims=("claim_id", "count"),
            total_billed=("claim_amount", "sum"),
            total_paid=("paid_amount", "sum"),
            avg_claim=("claim_amount", "mean"),
            n_denied=("is_denied", "sum"),
            n_members=("member_id", "nunique"),
        )
        .reset_index()
    )
    monthly["denial_rate"] = (monthly["n_denied"] / monthly["n_claims"]).round(4)
    monthly["total_billed"] = monthly["total_billed"].round(2)
    monthly["total_paid"] = monthly["total_paid"].round(2)
    monthly["avg_claim"] = monthly["avg_claim"].round(2)
    return monthly


def run(input_path: Path, out_dir: Path) -> dict:
    """Run the full ETL. Returns a small stats dict for reporting."""
    df = pd.read_csv(input_path)
    problems = validate(df)
    if problems:
        raise ValueError(f"Validation failed: {problems}")
    clean_df = clean(df)
    monthly = monthly_summary(clean_df)

    out_dir.mkdir(parents=True, exist_ok=True)
    clean_df.to_csv(out_dir / "claims_clean.csv", index=False)
    monthly.to_csv(out_dir / "monthly_summary.csv", index=False)
    stats = {
        "rows_in": len(df),
        "rows_out": len(clean_df),
        "rows_dropped": len(df) - len(clean_df),
        "months": len(monthly),
        "total_billed": round(float(clean_df["claim_amount"].sum()), 2),
        "total_paid": round(float(clean_df["paid_amount"].sum()), 2),
        "denial_rate": round(float(clean_df["is_denied"].mean()), 4),
    }
    return stats


def main() -> None:
    parser = argparse.ArgumentParser(description="Clean synthetic claims data.")
    parser.add_argument("--input", type=Path, default=Path("data/claims_synthetic.csv"))
    parser.add_argument("--out-dir", type=Path, default=Path("output"))
    args = parser.parse_args()
    stats = run(args.input, args.out_dir)
    print(f"ETL done: {stats['rows_out']:,} rows kept "
          f"({stats['rows_dropped']} dropped), {stats['months']} months")
    print(f"Total billed ${stats['total_billed']:,.2f}, "
          f"denial rate {stats['denial_rate']:.2%}")


if __name__ == "__main__":
    main()
