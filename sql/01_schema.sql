-- =============================================================
-- Global Financial Inclusion Analysis
-- Schema: PostgreSQL 14+
-- Source: World Bank Global Findex Database (2011–2021)
-- =============================================================

-- Drop and recreate for clean setup
DROP TABLE IF EXISTS findex_indicators CASCADE;
DROP TABLE IF EXISTS countries CASCADE;

-- Core country dimension table
CREATE TABLE countries (
    country_code    CHAR(3)       PRIMARY KEY,
    country_name    VARCHAR(100)  NOT NULL,
    region          VARCHAR(80)   NOT NULL,
    income_group    VARCHAR(40)   NOT NULL   -- 'Low', 'Lower-middle', 'Upper-middle', 'High'
);

-- Main fact table — one row per country per survey wave
CREATE TABLE findex_indicators (
    id                          SERIAL PRIMARY KEY,
    country_code                CHAR(3)       NOT NULL REFERENCES countries(country_code),
    survey_year                 SMALLINT      NOT NULL,  -- 2011, 2014, 2017, 2021

    -- Primary outcome variable
    account_ownership_pct       NUMERIC(5,2),  -- % adults with any financial account

    -- Mobile & digital
    mobile_money_pct            NUMERIC(5,2),  -- % adults using mobile money
    digital_payments_pct        NUMERIC(5,2),  -- % adults making/receiving digital payments

    -- Gender breakdown (account ownership)
    account_male_pct            NUMERIC(5,2),
    account_female_pct          NUMERIC(5,2),

    -- Borrowing behaviour
    borrowed_fin_inst_pct       NUMERIC(5,2),  -- % borrowed from a financial institution

    -- Macro / socioeconomic context
    gdp_per_capita_usd          NUMERIC(12,2),
    internet_usage_pct          NUMERIC(5,2),  -- % population using internet
    secondary_enrollment_pct    NUMERIC(5,2),  -- % gross secondary school enrolment

    UNIQUE (country_code, survey_year)
);

-- Indexes for query performance (good to mention in an interview)
CREATE INDEX idx_findex_year      ON findex_indicators (survey_year);
CREATE INDEX idx_findex_country   ON findex_indicators (country_code);
CREATE INDEX idx_findex_account   ON findex_indicators (account_ownership_pct DESC);

COMMENT ON TABLE findex_indicators IS 'World Bank Global Findex survey waves 2011, 2014, 2017, 2021';
COMMENT ON COLUMN findex_indicators.account_ownership_pct IS 'Primary KPI — % adults (15+) with account at financial institution or mobile money provider';
