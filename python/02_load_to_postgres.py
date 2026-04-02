"""
python/02_load_to_postgres.py
=============================
Programmatically creates the PostgreSQL schema and loads cleaned CSVs.
Replaces manual pgAdmin steps — run this once after 01_clean_raw_data.py.

Usage:
    python python/02_load_to_postgres.py

    # Or override connection settings via environment variables:
    DB_HOST=localhost DB_PORT=5432 DB_NAME=findex DB_USER=postgres DB_PASSWORD=secret \
        python python/02_load_to_postgres.py

Requires:
    pip install psycopg2-binary
    data/countries_clean.csv  (from 01_clean_raw_data.py)
    data/findex_clean.csv     (from 01_clean_raw_data.py)
"""

import os
import csv
import time
import psycopg2
from psycopg2 import sql
from psycopg2.extras import execute_values
from pathlib import Path

# ── Connection config (reads from env vars with sensible defaults) ─────────────
DB_CONFIG = {
    "host"    : os.getenv("DB_HOST",     "localhost"),
    "port"    : int(os.getenv("DB_PORT", "5432")),
    "dbname"  : os.getenv("DB_NAME",     "findex"),
    "user"    : os.getenv("DB_USER",     "postgres"),
    "password": os.getenv("DB_PASSWORD", ""),
}

ROOT     = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"


# ── DDL ────────────────────────────────────────────────────────────────────────
DDL = """
DROP TABLE IF EXISTS findex_indicators CASCADE;
DROP TABLE IF EXISTS countries CASCADE;

CREATE TABLE countries (
    country_code    CHAR(3)       PRIMARY KEY,
    country_name    VARCHAR(100)  NOT NULL,
    region          VARCHAR(80)   NOT NULL,
    income_group    VARCHAR(40)   NOT NULL
);

CREATE TABLE findex_indicators (
    id                          SERIAL PRIMARY KEY,
    country_code                CHAR(3)       NOT NULL REFERENCES countries(country_code),
    survey_year                 SMALLINT      NOT NULL,
    account_ownership_pct       NUMERIC(5,2),
    mobile_money_pct            NUMERIC(5,2),
    digital_payments_pct        NUMERIC(5,2),
    account_male_pct            NUMERIC(5,2),
    account_female_pct          NUMERIC(5,2),
    borrowed_fin_inst_pct       NUMERIC(5,2),
    gdp_per_capita_usd          NUMERIC(12,2),
    internet_usage_pct          NUMERIC(5,2),
    secondary_enrollment_pct    NUMERIC(5,2),
    UNIQUE (country_code, survey_year)
);

CREATE INDEX idx_findex_year    ON findex_indicators (survey_year);
CREATE INDEX idx_findex_country ON findex_indicators (country_code);
CREATE INDEX idx_findex_account ON findex_indicators (account_ownership_pct DESC);
"""

# ── Column order matching CSV output from 01_clean_raw_data.py ─────────────────
COUNTRIES_COLS = ["country_code", "country_name", "region", "income_group"]

INDICATORS_COLS = [
    "country_code", "survey_year",
    "account_ownership_pct", "mobile_money_pct", "digital_payments_pct",
    "account_male_pct", "account_female_pct", "borrowed_fin_inst_pct",
    "gdp_per_capita_usd", "internet_usage_pct", "secondary_enrollment_pct",
]


def connect(config: dict, retries: int = 3) -> psycopg2.extensions.connection:
    """Connect with retry logic — useful if PostgreSQL is slow to start."""
    for attempt in range(1, retries + 1):
        try:
            conn = psycopg2.connect(**config)
            conn.autocommit = False
            return conn
        except psycopg2.OperationalError as e:
            if attempt == retries:
                raise
            print(f"  Connection attempt {attempt} failed — retrying in 2s... ({e})")
            time.sleep(2)


def ensure_database(config: dict) -> None:
    """Create the target database if it doesn't already exist."""
    admin_config = {**config, "dbname": "postgres"}
    conn = psycopg2.connect(**admin_config)
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (config["dbname"],))
        if not cur.fetchone():
            cur.execute(sql.SQL("CREATE DATABASE {}").format(
                sql.Identifier(config["dbname"])
            ))
            print(f"  Created database '{config['dbname']}'")
        else:
            print(f"  Database '{config['dbname']}' already exists")
    conn.close()


def parse_nullable_float(value: str):
    """Return float or None — handles 'NA', '', 'nan' from CSV."""
    if value.strip().lower() in ("", "na", "nan", "none", "null"):
        return None
    try:
        return float(value)
    except ValueError:
        return None


def load_csv_rows(filepath: Path, columns: list) -> list[tuple]:
    """Read CSV and return list of tuples in the order of `columns`."""
    rows = []
    with open(filepath, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            record = []
            for col in columns:
                val = row.get(col, "")
                if col in ("country_code", "country_name", "region", "income_group"):
                    record.append(val.strip() if val.strip() else None)
                elif col == "survey_year":
                    record.append(int(val) if val.strip() else None)
                else:
                    record.append(parse_nullable_float(val))
            rows.append(tuple(record))
    return rows


def run_pipeline():
    print("=" * 55)
    print("  Global Financial Inclusion — PostgreSQL Pipeline")
    print("=" * 55)

    # 1. Ensure database exists
    print("\n[1/4] Checking database...")
    ensure_database(DB_CONFIG)

    # 2. Connect
    print("[2/4] Connecting...")
    conn = connect(DB_CONFIG)

    try:
        with conn.cursor() as cur:
            # 3. Create schema
            print("[3/4] Creating schema (dropping existing tables)...")
            cur.execute(DDL)

            # 4. Load countries
            countries_path = DATA_DIR / "countries_clean.csv"
            if not countries_path.exists():
                raise FileNotFoundError(
                    f"{countries_path} not found. Run python/01_clean_raw_data.py first."
                )
            countries_rows = load_csv_rows(countries_path, COUNTRIES_COLS)
            execute_values(
                cur,
                "INSERT INTO countries (country_code, country_name, region, income_group) VALUES %s",
                countries_rows,
            )
            print(f"       countries: {len(countries_rows)} rows loaded")

            # 5. Load indicators
            indicators_path = DATA_DIR / "findex_clean.csv"
            if not indicators_path.exists():
                raise FileNotFoundError(
                    f"{indicators_path} not found. Run python/01_clean_raw_data.py first."
                )
            indicators_rows = load_csv_rows(indicators_path, INDICATORS_COLS)

            # Filter to valid country codes (foreign key safety)
            valid_codes = {r[0] for r in countries_rows}
            filtered = [r for r in indicators_rows if r[0] in valid_codes]
            skipped = len(indicators_rows) - len(filtered)
            if skipped:
                print(f"       Warning: {skipped} indicator rows skipped (unmatched country_code)")

            execute_values(
                cur,
                f"""INSERT INTO findex_indicators
                    ({', '.join(INDICATORS_COLS)})
                    VALUES %s
                    ON CONFLICT (country_code, survey_year) DO NOTHING""",
                filtered,
            )
            print(f"       findex_indicators: {len(filtered)} rows loaded")

        conn.commit()
        print("\n[4/4] Running sanity check...")

        with conn.cursor() as cur:
            cur.execute("""
                SELECT survey_year, COUNT(*) AS countries,
                       ROUND(AVG(account_ownership_pct)::NUMERIC, 1) AS avg_account_pct
                FROM   findex_indicators
                GROUP  BY survey_year
                ORDER  BY survey_year
            """)
            rows = cur.fetchall()

        print(f"\n  {'Wave':<8} {'Countries':<12} {'Avg Account %'}")
        print(f"  {'-'*35}")
        for year, count, avg in rows:
            print(f"  {year:<8} {count:<12} {avg}%")

        print("\n  Pipeline complete.")
        print(f"  Connect string: postgresql://{DB_CONFIG['user']}@{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['dbname']}")

    except Exception as e:
        conn.rollback()
        print(f"\n  ERROR: {e}")
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    run_pipeline()
