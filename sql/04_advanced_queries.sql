-- =============================================================
-- Advanced Queries — Window Functions & CTEs
-- This file is what separates your SQL from a beginner's.
-- Every query here uses at least one advanced pattern.
-- =============================================================


-- ---------------------------------------------------------------
-- A1: Year-on-year improvement — which countries improved fastest?
--     Uses LAG() to compare each wave to the previous one
-- ---------------------------------------------------------------
WITH year_on_year AS (
    SELECT
        c.country_name,
        c.region,
        f.survey_year,
        f.account_ownership_pct,
        LAG(f.account_ownership_pct) OVER (
            PARTITION BY f.country_code
            ORDER BY f.survey_year
        ) AS prev_wave_pct
    FROM  findex_indicators f
    JOIN  countries c USING (country_code)
    WHERE f.account_ownership_pct IS NOT NULL
)
SELECT
    country_name,
    region,
    survey_year,
    account_ownership_pct,
    prev_wave_pct,
    ROUND(account_ownership_pct - prev_wave_pct, 1) AS pct_point_change,
    RANK() OVER (
        PARTITION BY survey_year
        ORDER BY (account_ownership_pct - prev_wave_pct) DESC
    ) AS improvement_rank
FROM  year_on_year
WHERE prev_wave_pct IS NOT NULL   -- exclude first wave (no prior to compare)
ORDER BY survey_year, improvement_rank;


-- ---------------------------------------------------------------
-- A2: Financial inclusion quartiles — NTILE partitioning
--     Useful for Power BI conditional formatting by tier
-- ---------------------------------------------------------------
WITH quartiled AS (
    SELECT
        c.country_name,
        c.region,
        c.income_group,
        f.account_ownership_pct,
        f.gdp_per_capita_usd,
        f.internet_usage_pct,
        NTILE(4) OVER (ORDER BY f.account_ownership_pct) AS inclusion_quartile
    FROM  findex_indicators f
    JOIN  countries c USING (country_code)
    WHERE f.survey_year = 2021
      AND f.account_ownership_pct IS NOT NULL
)
SELECT
    inclusion_quartile,
    CASE inclusion_quartile
        WHEN 1 THEN 'Q1 — Low Inclusion'
        WHEN 2 THEN 'Q2 — Emerging'
        WHEN 3 THEN 'Q3 — Developing'
        WHEN 4 THEN 'Q4 — High Inclusion'
    END                                                AS quartile_label,
    COUNT(*)                                           AS countries,
    ROUND(AVG(account_ownership_pct), 1)               AS avg_account_pct,
    ROUND(AVG(gdp_per_capita_usd), 0)                  AS avg_gdp_usd,
    ROUND(AVG(internet_usage_pct), 1)                  AS avg_internet_pct,
    -- Shows what share of countries in this quartile are "Low/Lower-middle income"
    ROUND(
        100.0 * SUM(CASE WHEN income_group IN ('Low', 'Lower-middle') THEN 1 ELSE 0 END)
        / COUNT(*),
    1)                                                 AS low_income_share_pct
FROM  quartiled
GROUP BY inclusion_quartile
ORDER BY inclusion_quartile;


-- ---------------------------------------------------------------
-- A3: Running total — cumulative global account ownership
--     Shows how global coverage built up from 2011 to 2021
-- ---------------------------------------------------------------
SELECT
    survey_year,
    ROUND(AVG(account_ownership_pct), 1)  AS global_avg_pct,
    -- Running average across waves (not per country — treating each wave as one data point)
    ROUND(
        AVG(AVG(account_ownership_pct)) OVER (
            ORDER BY survey_year
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ),
    1)                                    AS cumulative_running_avg,
    -- Absolute change vs 2011 baseline
    ROUND(
        AVG(account_ownership_pct)
        - FIRST_VALUE(AVG(account_ownership_pct)) OVER (ORDER BY survey_year),
    1)                                    AS pct_point_gain_since_2011
FROM  findex_indicators
WHERE account_ownership_pct IS NOT NULL
GROUP BY survey_year
ORDER BY survey_year;


-- ---------------------------------------------------------------
-- A4: Country performance vs regional peer average
--     Identifies over/under-performers within their region
-- ---------------------------------------------------------------
WITH regional_avg AS (
    SELECT
        c.country_name,
        c.region,
        c.income_group,
        f.account_ownership_pct,
        ROUND(
            AVG(f.account_ownership_pct) OVER (PARTITION BY c.region),
        1)                             AS regional_avg_pct,
        ROUND(
            AVG(f.account_ownership_pct) OVER (PARTITION BY c.income_group),
        1)                             AS income_group_avg_pct
    FROM  findex_indicators f
    JOIN  countries c USING (country_code)
    WHERE f.survey_year = 2021
      AND f.account_ownership_pct IS NOT NULL
)
SELECT
    country_name,
    region,
    income_group,
    account_ownership_pct,
    regional_avg_pct,
    income_group_avg_pct,
    ROUND(account_ownership_pct - regional_avg_pct,      1) AS vs_region_delta,
    ROUND(account_ownership_pct - income_group_avg_pct,  1) AS vs_income_group_delta,
    CASE
        WHEN account_ownership_pct > regional_avg_pct
         AND account_ownership_pct > income_group_avg_pct THEN 'Overperformer'
        WHEN account_ownership_pct < regional_avg_pct
         AND account_ownership_pct < income_group_avg_pct THEN 'Underperformer'
        ELSE 'In line with peers'
    END                                                     AS peer_comparison
FROM  regional_avg
ORDER BY vs_region_delta DESC;


-- ---------------------------------------------------------------
-- A5: Cohort transition — did countries move income groups?
--     (Requires income_group data across waves — flag if not available)
-- ---------------------------------------------------------------
-- Interview talking point: "I used a self-join to track structural change
--  in country classification across the four survey waves."
SELECT
    c.country_name,
    f_2011.account_ownership_pct   AS ownership_2011,
    f_2021.account_ownership_pct   AS ownership_2021,
    ROUND(
        f_2021.account_ownership_pct - f_2011.account_ownership_pct,
    1)                             AS total_gain_ppt,
    -- Quartile in 2011 vs 2021 to show structural movement
    NTILE(4) OVER (ORDER BY f_2011.account_ownership_pct) AS quartile_2011,
    NTILE(4) OVER (ORDER BY f_2021.account_ownership_pct) AS quartile_2021
FROM  countries c
JOIN  findex_indicators f_2011 ON f_2011.country_code = c.country_code AND f_2011.survey_year = 2011
JOIN  findex_indicators f_2021 ON f_2021.country_code = c.country_code AND f_2021.survey_year = 2021
WHERE f_2011.account_ownership_pct IS NOT NULL
  AND f_2021.account_ownership_pct IS NOT NULL
ORDER BY total_gain_ppt DESC;
