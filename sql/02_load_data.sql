-- =============================================================
-- Data Loading — run AFTER 01_schema.sql
-- =============================================================
-- INSTRUCTIONS:
--   1. Download Global Findex 2021 from:
--      https://datatopics.worldbank.org/financialinclusion/
--   2. Export/clean to CSV using python/01_clean_raw_data.py
--   3. Place cleaned CSVs in data/ folder
--   4. Run this script from pgAdmin Query Tool
--      (update the file paths below to your local absolute paths)
-- =============================================================

-- Load country dimension
COPY countries (country_code, country_name, region, income_group)
FROM 'C:/path/to/project/data/countries_clean.csv'
WITH (FORMAT CSV, HEADER TRUE, ENCODING 'UTF8');

-- Load indicator fact table
COPY findex_indicators (
    country_code, survey_year,
    account_ownership_pct, mobile_money_pct, digital_payments_pct,
    account_male_pct, account_female_pct,
    borrowed_fin_inst_pct,
    gdp_per_capita_usd, internet_usage_pct, secondary_enrollment_pct
)
FROM 'C:/path/to/project/data/findex_clean.csv'
WITH (FORMAT CSV, HEADER TRUE, NULL 'NA', ENCODING 'UTF8');

-- Quick sanity check after load
SELECT
    survey_year,
    COUNT(*)                             AS countries_in_wave,
    ROUND(AVG(account_ownership_pct), 1) AS avg_account_ownership
FROM  findex_indicators
GROUP BY survey_year
ORDER BY survey_year;
