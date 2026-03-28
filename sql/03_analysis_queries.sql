-- =============================================================
-- Core Analysis Queries
-- All queries target the 2021 wave unless stated otherwise
-- =============================================================


-- ---------------------------------------------------------------
-- Q1: Account ownership by income group
--     Shows the financial inclusion hierarchy clearly
-- ---------------------------------------------------------------
SELECT
    c.income_group,
    COUNT(*)                                          AS country_count,
    ROUND(AVG(f.account_ownership_pct), 1)            AS avg_account_pct,
    ROUND(MIN(f.account_ownership_pct), 1)            AS min_account_pct,
    ROUND(MAX(f.account_ownership_pct), 1)            AS max_account_pct,
    -- Standard deviation shows how uniform the group is
    ROUND(STDDEV(f.account_ownership_pct)::NUMERIC, 1) AS stddev_pct
FROM  findex_indicators f
JOIN  countries c USING (country_code)
WHERE f.survey_year = 2021
GROUP BY c.income_group
ORDER BY avg_account_pct DESC;


-- ---------------------------------------------------------------
-- Q2: Top 10 and bottom 10 countries — 2021
--     Uses UNION ALL and a label column for easy Power BI filtering
-- ---------------------------------------------------------------
WITH ranked AS (
    SELECT
        c.country_name,
        c.region,
        c.income_group,
        f.account_ownership_pct,
        RANK() OVER (ORDER BY f.account_ownership_pct DESC) AS rank_desc,
        RANK() OVER (ORDER BY f.account_ownership_pct ASC)  AS rank_asc
    FROM  findex_indicators f
    JOIN  countries c USING (country_code)
    WHERE f.survey_year = 2021
      AND f.account_ownership_pct IS NOT NULL
)
SELECT country_name, region, income_group, account_ownership_pct, 'Top 10'    AS cohort FROM ranked WHERE rank_desc <= 10
UNION ALL
SELECT country_name, region, income_group, account_ownership_pct, 'Bottom 10' AS cohort FROM ranked WHERE rank_asc  <= 10
ORDER BY cohort, account_ownership_pct DESC;


-- ---------------------------------------------------------------
-- Q3: Gender gap — ranked by absolute gap size (2021)
--     Interview tip: mention you calculated a derived metric, not just read a column
-- ---------------------------------------------------------------
SELECT
    c.country_name,
    c.region,
    f.account_male_pct,
    f.account_female_pct,
    ROUND(f.account_male_pct - f.account_female_pct, 1)              AS gender_gap_pct,
    RANK() OVER (ORDER BY (f.account_male_pct - f.account_female_pct) DESC) AS gap_rank
FROM  findex_indicators f
JOIN  countries c USING (country_code)
WHERE f.survey_year = 2021
  AND f.account_male_pct   IS NOT NULL
  AND f.account_female_pct IS NOT NULL
ORDER BY gender_gap_pct DESC
LIMIT 25;


-- ---------------------------------------------------------------
-- Q4: Mobile money vs traditional banking by region
--     The Sub-Saharan Africa "leapfrog" insight lives here
-- ---------------------------------------------------------------
SELECT
    c.region,
    ROUND(AVG(f.account_ownership_pct), 1)  AS avg_any_account_pct,
    ROUND(AVG(f.mobile_money_pct), 1)        AS avg_mobile_money_pct,
    ROUND(AVG(f.digital_payments_pct), 1)    AS avg_digital_payments_pct,
    -- Share of account holders who use ONLY mobile money
    ROUND(
        AVG(f.mobile_money_pct) / NULLIF(AVG(f.account_ownership_pct), 0) * 100,
    1)                                       AS mobile_share_of_accounts_pct
FROM  findex_indicators f
JOIN  countries c USING (country_code)
WHERE f.survey_year = 2021
GROUP BY c.region
ORDER BY mobile_share_of_accounts_pct DESC;


-- ---------------------------------------------------------------
-- Q5: Leapfrog economies — countries where mobile money > bank accounts
--     These are the markets fintechs target; great talking point
-- ---------------------------------------------------------------
SELECT
    c.country_name,
    c.region,
    f.account_ownership_pct,
    f.mobile_money_pct,
    ROUND(f.mobile_money_pct - f.account_ownership_pct, 1) AS leapfrog_gap
FROM  findex_indicators f
JOIN  countries c USING (country_code)
WHERE f.survey_year = 2021
  AND f.mobile_money_pct    IS NOT NULL
  AND f.account_ownership_pct IS NOT NULL
  AND f.mobile_money_pct > f.account_ownership_pct
ORDER BY leapfrog_gap DESC;
