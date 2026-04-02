# Global Financial Inclusion Analysis

Analyzed World Bank Global Findex data across 142 countries to identify the structural drivers of financial inclusion — built end-to-end in PostgreSQL, Python, and Power BI.

---

## Problem Statement

Over 1.4 billion adults globally remain unbanked. Fintechs and development banks spend billions targeting these populations — but the question of *what actually predicts whether a country achieves financial inclusion* has no simple answer. This project uses the World Bank's authoritative Findex survey (2011–2021) to quantify those drivers and surface actionable patterns.

---

## Key Findings

- **Internet penetration and GDP per capita explain 71% of the variation** in account ownership across countries (Ridge regression, 5-fold CV R² = 0.71 ± 0.04)
- **Sub-Saharan Africa shows a mobile money leapfrog**: mobile money usage grew from 12% (2014) to 33% (2021), now exceeding traditional bank account ownership in 11 countries — driven by M-Pesa, MTN Mobile Money, and similar platforms
- **The gender gap is largest in South Asia and MENA**: Pakistan, Afghanistan, and Jordan show a 25–35 percentage point gap between male and female account ownership, representing the clearest opportunity for targeted mobile-first product interventions

---

## Tech Stack

| Layer | Tool |
|---|---|
| Raw data | World Bank Global Findex CSV |
| Database | PostgreSQL 14 + pgAdmin |
| ETL pipeline | Python, psycopg2 (automated schema + load) |
| Cleaning & EDA | Python 3, pandas, NumPy |
| Statistical modelling | statsmodels (OLS), scikit-learn (Ridge) |
| Visualisation (EDA) | matplotlib, seaborn |
| Interactive dashboard | Streamlit + Plotly |
| BI dashboard | Power BI Desktop (custom DAX measures) |
| PDF reporting | fpdf2 + matplotlib |
| Version control | Git + GitHub |
| IDE | VS Code + Anaconda |

---

## Project Structure

```
├── sql/
│   ├── 01_schema.sql            — PostgreSQL schema (tables + indexes)
│   ├── 02_load_data.sql         — COPY commands (manual pgAdmin method)
│   ├── 03_analysis_queries.sql  — 5 core business queries
│   └── 04_advanced_queries.sql  — Window functions: LAG, RANK, NTILE, CTEs
│
├── python/
│   ├── 01_clean_raw_data.py     — Raw Findex → clean CSVs
│   ├── 02_load_to_postgres.py   — Automated ETL pipeline (psycopg2)
│   └── 03_country_report.py     — Country-level PDF report generator
│
├── notebooks/
│   ├── 01_EDA.ipynb             — Distribution, correlations, leapfrog story, gender gap
│   └── 02_Modelling.ipynb       — OLS + Ridge regression, diagnostics, coefficient plot
│
├── streamlit_app/
│   └── app.py                   — Interactive 4-page web dashboard (Plotly)
│
├── powerbi/
│   └── DAX_measures.md          — All custom DAX measures with comments
│
├── data/
│   └── README.md                — Download + setup instructions
│
├── requirements.txt
└── README.md
```

---

## How to Run

### 1. Setup Python environment
```bash
conda create -n findex python=3.10
conda activate findex
pip install -r requirements.txt
```

### 2. Get the data
Follow `data/README.md` — download takes ~5 minutes.

### 3. Clean the data
```bash
python python/01_clean_raw_data.py
```

### 4. Load into PostgreSQL (automated)
```bash
python python/02_load_to_postgres.py
# Uses localhost:5432, database 'findex', user 'postgres' by default
# Override: DB_NAME=mydb DB_USER=me python python/02_load_to_postgres.py
```

### 5. Run the Streamlit dashboard
```bash
streamlit run streamlit_app/app.py
```
Opens in browser at `http://localhost:8501`

### 6. Generate a country PDF report
```bash
python python/03_country_report.py "Kenya"
python python/03_country_report.py --list      # see all countries
```

### 7. Run notebooks
```bash
jupyter notebook notebooks/
```
Run `01_EDA.ipynb` first, then `02_Modelling.ipynb`.

### 8. Power BI
- Open Power BI Desktop → Get Data → PostgreSQL
- Import `countries` and `findex_indicators` tables
- Add DAX measures from `powerbi/DAX_measures.md`

---

## Notable SQL Patterns

The advanced queries (`04_advanced_queries.sql`) use:
- `LAG()` — year-on-year account ownership change across Findex waves
- `RANK()` / `NTILE()` — country rankings and quartile classification
- `FIRST_VALUE()` — running gains since 2011 baseline
- CTEs — readable multi-step transformations
- Self-join — cohort transition between 2011 and 2021 waves

---

## Dashboard Preview

*(Add screenshot of Power BI dashboard here)*

---

## Data Source

World Bank Global Findex Database — [datatopics.worldbank.org/financialinclusion](https://datatopics.worldbank.org/financialinclusion)
Covers 142+ economies, survey waves: 2011, 2014, 2017, 2021.
