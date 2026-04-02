"""
01_clean_raw_data.py
====================
Reads the raw World Bank Global Findex Excel download and produces
two clean CSVs ready to COPY into PostgreSQL:
  - data/countries_clean.csv
  - data/findex_clean.csv

Run from project root:
    python python/01_clean_raw_data.py

Expects:
    data/raw/GlobalFindex_2021.xlsx   (or .csv — adjust RAW_FILE below)
"""

import pandas as pd
import numpy as np
from pathlib import Path

# ── Paths ──────────────────────────────────────────────────────────────────────
ROOT       = Path(__file__).resolve().parent.parent
RAW_FILE   = ROOT / "data" / "raw" / "GlobalFindex_2021.xlsx"
OUT_DIR    = ROOT / "data"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# ── Column mapping from World Bank headers → our schema names ──────────────────
# Adjust these keys to match the actual column names in your downloaded file.
COLUMN_MAP = {
    "Economy"                                          : "country_name",
    "Economy Code"                                     : "country_code",
    "Region"                                           : "region",
    "Income group"                                     : "income_group",
    "Year"                                             : "survey_year",
    # Primary KPI
    "Account (% age 15+)"                              : "account_ownership_pct",
    # Mobile
    "Mobile money account (% age 15+)"                 : "mobile_money_pct",
    "Made or received a digital payment (% age 15+)"   : "digital_payments_pct",
    # Gender
    "Account, male (% age 15+)"                        : "account_male_pct",
    "Account, female (% age 15+)"                      : "account_female_pct",
    # Borrowing
    "Borrowed from a financial institution (% age 15+)": "borrowed_fin_inst_pct",
}

# Macro columns come from a separate World Bank WDI extract.
# If you have them in the same file, add mappings here.
MACRO_COLUMNS = ["gdp_per_capita_usd", "internet_usage_pct", "secondary_enrollment_pct"]


def load_raw(path: Path) -> pd.DataFrame:
    """Load the raw Findex file — handles both Excel and CSV."""
    if path.suffix in (".xlsx", ".xls"):
        df = pd.read_excel(path, dtype=str)
    else:
        df = pd.read_csv(path, dtype=str)
    return df


def clean_findex(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Returns (countries_df, indicators_df) after:
      - renaming columns
      - converting numeric columns
      - standardising income group labels
      - dropping rows with no primary KPI
    """
    # Keep only columns we care about
    raw_cols = [c for c in COLUMN_MAP if c in df.columns]
    df = df[raw_cols].rename(columns=COLUMN_MAP)

    # ── Numeric conversion ───────────────────────────────────────────────────
    numeric_cols = [
        "survey_year", "account_ownership_pct", "mobile_money_pct",
        "digital_payments_pct", "account_male_pct", "account_female_pct",
        "borrowed_fin_inst_pct",
    ]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # ── Standardise income group labels ─────────────────────────────────────
    income_map = {
        "Low income"           : "Low",
        "Lower middle income"  : "Lower-middle",
        "Upper middle income"  : "Upper-middle",
        "High income"          : "High",
    }
    df["income_group"] = df["income_group"].map(income_map).fillna(df["income_group"])

    # ── Drop rows with no primary KPI AND no country identifier ─────────────
    df = df.dropna(subset=["country_code", "country_name"])

    # ── Pad 2-char ISO codes (edge cases in World Bank data) ─────────────────
    df["country_code"] = df["country_code"].str.upper().str.strip()

    # ── Split into dimension + fact ──────────────────────────────────────────
    countries_df = (
        df[["country_code", "country_name", "region", "income_group"]]
        .drop_duplicates(subset="country_code")
        .sort_values("country_code")
        .reset_index(drop=True)
    )

    indicators_df = df.drop(columns=["country_name", "region", "income_group"])

    # Add macro columns as NaN placeholders if not present
    for col in MACRO_COLUMNS:
        if col not in indicators_df.columns:
            indicators_df[col] = np.nan

    # Keep only rows where survey_year is a known Findex wave
    indicators_df = indicators_df[
        indicators_df["survey_year"].isin([2011, 2014, 2017, 2021])
    ]

    indicators_df = indicators_df.sort_values(
        ["country_code", "survey_year"]
    ).reset_index(drop=True)

    return countries_df, indicators_df


def main():
    print(f"Loading: {RAW_FILE}")
    raw = load_raw(RAW_FILE)
    print(f"  Raw shape: {raw.shape}")

    countries, indicators = clean_findex(raw)

    print(f"  Countries: {len(countries)}")
    print(f"  Indicator rows: {len(indicators)}")
    print(f"  Waves: {sorted(indicators['survey_year'].dropna().unique().astype(int))}")

    countries_path  = OUT_DIR / "countries_clean.csv"
    indicators_path = OUT_DIR / "findex_clean.csv"

    countries.to_csv(countries_path,  index=False)
    indicators.to_csv(indicators_path, index=False)

    print(f"\nSaved:\n  {countries_path}\n  {indicators_path}")
    print("\nIncome group distribution:")
    print(countries["income_group"].value_counts().to_string())


if __name__ == "__main__":
    main()
