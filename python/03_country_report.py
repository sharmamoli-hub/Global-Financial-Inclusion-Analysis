"""
python/03_country_report.py
===========================
Generates a 2-page PDF summary for any country in the dataset.

Usage:
    python python/03_country_report.py "Kenya"
    python python/03_country_report.py "India" --output reports/India_report.pdf
    python python/03_country_report.py --list       # list all available countries

Requires:
    pip install fpdf2 matplotlib
    data/countries_clean.csv + data/findex_clean.csv (from 01_clean_raw_data.py)
"""

import argparse
import sys
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")  # non-interactive backend — safe for script use
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from io import BytesIO
from pathlib import Path
from fpdf import FPDF
from fpdf.enums import XPos, YPos

ROOT     = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
OUT_DIR  = ROOT / "reports"

INCOME_ORDER = ["Low", "Lower-middle", "Upper-middle", "High"]
WAVES        = [2011, 2014, 2017, 2021]

BRAND_BLUE   = (41,  128, 185)
BRAND_ORANGE = (230, 126,  34)
BRAND_GREEN  = (39,  174,  96)
LIGHT_GREY   = (245, 245, 245)
MID_GREY     = (150, 150, 150)
DARK         = (40,  40,   40)


# ── Data helpers ───────────────────────────────────────────────────────────────

def load_data():
    countries  = pd.read_csv(DATA_DIR / "countries_clean.csv")
    indicators = pd.read_csv(DATA_DIR / "findex_clean.csv")
    return indicators.merge(countries, on="country_code", how="left")


def get_country(df: pd.DataFrame, name: str) -> dict:
    """Return dict with all data for a country, raise ValueError if not found."""
    match = df[df["country_name"].str.lower() == name.lower()]
    if match.empty:
        close = df[df["country_name"].str.lower().str.contains(name.lower())]
        if not close.empty:
            suggestions = close["country_name"].unique().tolist()
            raise ValueError(f"Country '{name}' not found. Did you mean: {suggestions}?")
        raise ValueError(f"Country '{name}' not found.")

    code   = match["country_code"].iloc[0]
    cname  = match["country_name"].iloc[0]
    region = match["region"].iloc[0]
    income = match["income_group"].iloc[0]

    rows_by_year = {int(row["survey_year"]): row for _, row in match.iterrows()
                    if not pd.isna(row["survey_year"])}
    latest = rows_by_year.get(2021) or rows_by_year.get(max(rows_by_year.keys()))

    return {
        "code"        : code,
        "name"        : cname,
        "region"      : region,
        "income_group": income,
        "rows"        : rows_by_year,
        "latest"      : latest,
    }


def regional_avg(df: pd.DataFrame, region: str, year: int, col: str):
    sub = df[(df["region"] == region) & (df["survey_year"] == year)][col].dropna()
    return sub.mean() if len(sub) else None


def income_avg(df: pd.DataFrame, income_group: str, year: int, col: str):
    sub = df[(df["income_group"] == income_group) & (df["survey_year"] == year)][col].dropna()
    return sub.mean() if len(sub) else None


# ── Chart generators — return PNG bytes ───────────────────────────────────────

def chart_trend(country: dict) -> bytes:
    """Line chart: account ownership over all available waves."""
    years  = sorted(country["rows"].keys())
    values = [country["rows"][y]["account_ownership_pct"] for y in years]

    fig, ax = plt.subplots(figsize=(6, 2.8))
    ax.plot(years, values, marker="o", linewidth=2.5, color="#2980b9")
    for x, y in zip(years, values):
        if pd.notna(y):
            ax.annotate(f"{y:.1f}%", (x, y), textcoords="offset points",
                        xytext=(0, 8), ha="center", fontsize=9)
    ax.set_xticks(years)
    ax.set_ylim(0, 105)
    ax.set_ylabel("Account Ownership (%)")
    ax.set_title("Account Ownership Over Time", fontsize=11, fontweight="bold")
    ax.grid(axis="y", alpha=0.3)
    ax.spines[["top", "right"]].set_visible(False)
    plt.tight_layout(pad=0.5)

    buf = BytesIO()
    plt.savefig(buf, format="png", dpi=140)
    plt.close(fig)
    buf.seek(0)
    return buf.read()


def chart_peer_comparison(df: pd.DataFrame, country: dict) -> bytes:
    """Horizontal bar: country vs regional avg vs income group avg (2021)."""
    latest = country["latest"]
    country_val = latest["account_ownership_pct"] if pd.notna(latest["account_ownership_pct"]) else 0
    reg_val     = regional_avg(df, country["region"],       2021, "account_ownership_pct") or 0
    inc_val     = income_avg(df,  country["income_group"],  2021, "account_ownership_pct") or 0

    labels = [country["name"], f'{country["region"]} avg', f'{country["income_group"]} income avg']
    values = [country_val, reg_val, inc_val]
    colors = ["#2980b9", "#95a5a6", "#bdc3c7"]

    fig, ax = plt.subplots(figsize=(6, 2.2))
    bars = ax.barh(labels, values, color=colors, height=0.5)
    for bar, val in zip(bars, values):
        ax.text(val + 0.5, bar.get_y() + bar.get_height() / 2,
                f"{val:.1f}%", va="center", fontsize=9)
    ax.set_xlim(0, 110)
    ax.set_xlabel("Account Ownership (%)")
    ax.set_title("Peer Comparison (2021)", fontsize=11, fontweight="bold")
    ax.spines[["top", "right"]].set_visible(False)
    ax.invert_yaxis()
    plt.tight_layout(pad=0.5)

    buf = BytesIO()
    plt.savefig(buf, format="png", dpi=140)
    plt.close(fig)
    buf.seek(0)
    return buf.read()


def chart_indicators_radar(country: dict) -> bytes:
    """Bar chart of key 2021 indicators for the country."""
    latest = country["latest"]
    metrics = {
        "Account\nOwnership": latest.get("account_ownership_pct"),
        "Mobile\nMoney":      latest.get("mobile_money_pct"),
        "Digital\nPayments":  latest.get("digital_payments_pct"),
        "Borrowed\nFin. Inst":latest.get("borrowed_fin_inst_pct"),
        "Internet\nUsage":    latest.get("internet_usage_pct"),
    }
    labels = list(metrics.keys())
    values = [v if pd.notna(v) else 0 for v in metrics.values()]
    missing = [pd.isna(v) for v in metrics.values()]

    fig, ax = plt.subplots(figsize=(6, 2.8))
    bars = ax.bar(labels, values,
                  color=["#95a5a6" if m else "#2980b9" for m in missing],
                  width=0.55, edgecolor="white")
    for bar, val, m in zip(bars, values, missing):
        label = "N/A" if m else f"{val:.1f}%"
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 1,
                label, ha="center", fontsize=9)
    ax.set_ylim(0, 115)
    ax.set_ylabel("%")
    ax.set_title("Key Inclusion Indicators (2021)", fontsize=11, fontweight="bold")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", alpha=0.3)
    plt.tight_layout(pad=0.5)

    buf = BytesIO()
    plt.savefig(buf, format="png", dpi=140)
    plt.close(fig)
    buf.seek(0)
    return buf.read()


# ── PDF builder ────────────────────────────────────────────────────────────────

class FinancialInclusionReport(FPDF):
    def __init__(self, country_name: str):
        super().__init__()
        self.country_name = country_name
        self.set_margins(15, 15, 15)
        self.set_auto_page_break(auto=True, margin=15)

    def header(self):
        self.set_fill_color(*BRAND_BLUE)
        self.rect(0, 0, 210, 12, style="F")
        self.set_font("Helvetica", "B", 9)
        self.set_text_color(255, 255, 255)
        self.set_xy(10, 3)
        self.cell(0, 6, f"Global Financial Inclusion Analysis  ·  {self.country_name}")
        self.set_text_color(*DARK)

    def footer(self):
        self.set_y(-12)
        self.set_font("Helvetica", "", 8)
        self.set_text_color(*MID_GREY)
        self.cell(0, 5, f"Source: World Bank Global Findex Database  ·  Page {self.page_no()}", align="C")
        self.set_text_color(*DARK)

    def section_title(self, title: str):
        self.ln(4)
        self.set_font("Helvetica", "B", 12)
        self.set_fill_color(*LIGHT_GREY)
        self.set_draw_color(*BRAND_BLUE)
        self.set_line_width(0.5)
        self.cell(0, 8, f"  {title}", border="L", fill=True,
                  new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.ln(2)

    def kpi_row(self, items: list[tuple]):
        """
        items: list of (label, value, note) tuples — renders as a row of KPI boxes.
        """
        col_width = (self.w - 30) / len(items)
        for label, value, note in items:
            x = self.get_x()
            y = self.get_y()
            self.set_fill_color(*LIGHT_GREY)
            self.rect(x, y, col_width - 2, 22, style="F")
            self.set_font("Helvetica", "", 8)
            self.set_text_color(*MID_GREY)
            self.set_xy(x + 2, y + 2)
            self.cell(col_width - 4, 5, label)
            self.set_font("Helvetica", "B", 16)
            self.set_text_color(*BRAND_BLUE)
            self.set_xy(x + 2, y + 7)
            self.cell(col_width - 4, 9, str(value))
            self.set_font("Helvetica", "", 7)
            self.set_text_color(*MID_GREY)
            self.set_xy(x + 2, y + 16)
            self.cell(col_width - 4, 4, str(note))
            self.set_xy(x + col_width, y)
        self.set_text_color(*DARK)
        self.ln(26)

    def add_image_from_bytes(self, img_bytes: bytes, w: float, h: float = 0):
        tmp = Path(ROOT / "data" / "_tmp_chart.png")
        tmp.write_bytes(img_bytes)
        self.image(str(tmp), w=w, h=h)
        tmp.unlink(missing_ok=True)


def build_report(country_name: str, output_path: Path, df: pd.DataFrame) -> Path:
    country = get_country(df, country_name)
    latest  = country["latest"]

    def fmt(val, suffix="%", fallback="N/A"):
        if pd.isna(val):
            return fallback
        return f"{val:.1f}{suffix}"

    # Pre-render charts
    trend_img   = chart_trend(country)
    peer_img    = chart_peer_comparison(df, country)
    indic_img   = chart_indicators_radar(country)

    # Build PDF
    pdf = FinancialInclusionReport(country["name"])

    # ── PAGE 1 ─────────────────────────────────────────────────────────────────
    pdf.add_page()

    # Hero title
    pdf.set_font("Helvetica", "B", 22)
    pdf.set_text_color(*BRAND_BLUE)
    pdf.ln(4)
    pdf.cell(0, 12, country["name"], new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 11)
    pdf.set_text_color(*MID_GREY)
    pdf.cell(0, 6, f"{country['region']}  ·  {country['income_group']} income  ·  ISO: {country['code']}",
             new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_text_color(*DARK)
    pdf.ln(2)

    # KPI row
    gender_gap = None
    if pd.notna(latest.get("account_male_pct")) and pd.notna(latest.get("account_female_pct")):
        gender_gap = latest["account_male_pct"] - latest["account_female_pct"]

    pdf.kpi_row([
        ("Account Ownership",  fmt(latest.get("account_ownership_pct")), "% of adults, 2021"),
        ("Mobile Money",       fmt(latest.get("mobile_money_pct")),      "% of adults, 2021"),
        ("Gender Gap",         fmt(gender_gap, " ppt"),                  "Male − Female"),
        ("Internet Usage",     fmt(latest.get("internet_usage_pct")),    "% population, 2021"),
    ])

    # Trend chart + peer comparison side by side
    pdf.section_title("Financial Inclusion Over Time")
    x_start = pdf.l_margin
    pdf.add_image_from_bytes(trend_img, w=90)
    pdf.set_xy(x_start + 95, pdf.get_y() - 55)
    pdf.add_image_from_bytes(peer_img, w=90)

    # Indicators chart
    pdf.section_title("Key Inclusion Indicators (2021)")
    pdf.add_image_from_bytes(indic_img, w=160)

    # ── PAGE 2 ─────────────────────────────────────────────────────────────────
    pdf.add_page()
    pdf.section_title("Detailed Indicator Table")

    # Table header
    pdf.set_font("Helvetica", "B", 9)
    pdf.set_fill_color(*BRAND_BLUE)
    pdf.set_text_color(255, 255, 255)
    for header, w in [("Indicator", 80), ("2011", 25), ("2014", 25), ("2017", 25), ("2021", 25)]:
        pdf.cell(w, 7, header, border=1, fill=True, align="C")
    pdf.ln()
    pdf.set_text_color(*DARK)

    indicator_rows = [
        ("Account Ownership (%)",        "account_ownership_pct"),
        ("Mobile Money (%)",             "mobile_money_pct"),
        ("Digital Payments (%)",         "digital_payments_pct"),
        ("Account — Male (%)",           "account_male_pct"),
        ("Account — Female (%)",         "account_female_pct"),
        ("Borrowed from FI (%)",         "borrowed_fin_inst_pct"),
        ("GDP per Capita (USD)",         "gdp_per_capita_usd"),
        ("Internet Usage (%)",           "internet_usage_pct"),
        ("Secondary Enrollment (%)",     "secondary_enrollment_pct"),
    ]

    for i, (label, col) in enumerate(indicator_rows):
        fill = (i % 2 == 0)
        pdf.set_fill_color(*LIGHT_GREY) if fill else pdf.set_fill_color(255, 255, 255)
        pdf.set_font("Helvetica", "", 9)
        pdf.cell(80, 6, f"  {label}", border=1, fill=fill)
        for yr in WAVES:
            row = country["rows"].get(yr)
            if row is not None:
                val = row.get(col)
                if col == "gdp_per_capita_usd":
                    cell_val = f"${val:,.0f}" if pd.notna(val) else "—"
                else:
                    cell_val = f"{val:.1f}%" if pd.notna(val) else "—"
            else:
                cell_val = "—"
            pdf.cell(25, 6, cell_val, border=1, fill=fill, align="C")
        pdf.ln()

    # Analytical notes
    pdf.section_title("Analytical Notes")
    pdf.set_font("Helvetica", "", 9)

    notes = []

    # Trend direction
    years_available = sorted(country["rows"].keys())
    if len(years_available) >= 2:
        first_val = country["rows"][years_available[0]].get("account_ownership_pct")
        last_val  = latest.get("account_ownership_pct")
        if pd.notna(first_val) and pd.notna(last_val):
            change = last_val - first_val
            direction = "increased" if change > 0 else "decreased"
            notes.append(
                f"Account ownership {direction} by {abs(change):.1f} percentage points "
                f"from {years_available[0]} to 2021 ({first_val:.1f}% → {last_val:.1f}%)."
            )

    # Leapfrog check
    mob = latest.get("mobile_money_pct")
    acc = latest.get("account_ownership_pct")
    if pd.notna(mob) and pd.notna(acc):
        if mob > acc:
            notes.append(
                f"Leapfrog economy: mobile money usage ({mob:.1f}%) exceeds overall account "
                f"ownership ({acc:.1f}%), indicating mobile-first financial inclusion."
            )
        elif mob > 20:
            notes.append(
                f"Mobile money is significant ({mob:.1f}%) but has not yet surpassed "
                f"traditional account ownership ({acc:.1f}%)."
            )

    # Gender gap note
    if gender_gap is not None:
        if gender_gap > 15:
            notes.append(
                f"Large gender gap ({gender_gap:.1f} ppt): women significantly underserved. "
                f"Targeted mobile-first products could accelerate female inclusion."
            )
        elif gender_gap < 3:
            notes.append(
                f"Gender gap is minimal ({gender_gap:.1f} ppt) — relatively equitable access."
            )

    # Peer comparison
    reg_avg = regional_avg(df, country["region"], 2021, "account_ownership_pct")
    if reg_avg and pd.notna(acc):
        delta = acc - reg_avg
        comparison = "above" if delta > 0 else "below"
        notes.append(
            f"Account ownership is {abs(delta):.1f} ppt {comparison} the "
            f"{country['region']} regional average ({reg_avg:.1f}%)."
        )

    for note in notes:
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(0, 5.5, f"• {note}")
        pdf.ln(1)

    if not notes:
        pdf.cell(0, 6, "Insufficient data for automated analysis.")

    # Save
    output_path.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(output_path))
    return output_path


# ── CLI ────────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Generate a country-level financial inclusion PDF report.")
    parser.add_argument("country", nargs="?", help="Country name (e.g. 'Kenya')")
    parser.add_argument("--output", "-o", help="Output PDF path (default: reports/<Country>.pdf)")
    parser.add_argument("--list",   "-l", action="store_true", help="List all available countries")
    args = parser.parse_args()

    try:
        df = load_data()
    except FileNotFoundError as e:
        print(f"Error: {e}\nRun python/01_clean_raw_data.py first.")
        sys.exit(1)

    if args.list:
        countries = sorted(df["country_name"].dropna().unique())
        print(f"Available countries ({len(countries)}):\n")
        for i, c in enumerate(countries, 1):
            print(f"  {i:3}. {c}")
        return

    if not args.country:
        parser.print_help()
        sys.exit(1)

    output_path = Path(args.output) if args.output else OUT_DIR / f"{args.country.replace(' ', '_')}_report.pdf"

    print(f"Generating report for: {args.country}")
    try:
        path = build_report(args.country, output_path, df)
        print(f"Saved: {path}")
    except ValueError as e:
        print(f"Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
