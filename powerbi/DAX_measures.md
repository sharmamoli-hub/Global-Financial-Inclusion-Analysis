# Power BI DAX Measures
## Global Financial Inclusion Dashboard

Paste each measure into Power BI via: **Table Tools → New Measure** (or right-click your table).

---

### Page 1 — Global Overview KPIs

```dax
-- Global average account ownership (2021 wave only)
Global Avg Account Ownership =
CALCULATE(
    AVERAGEX(
        FILTER(findex_indicators, findex_indicators[survey_year] = 2021),
        findex_indicators[account_ownership_pct]
    )
)

-- Global average gender gap
Global Gender Gap =
CALCULATE(
    AVERAGEX(
        FILTER(
            findex_indicators,
            findex_indicators[survey_year] = 2021
                && NOT ISBLANK(findex_indicators[account_male_pct])
                && NOT ISBLANK(findex_indicators[account_female_pct])
        ),
        findex_indicators[account_male_pct] - findex_indicators[account_female_pct]
    )
)

-- Countries above 80% account ownership
High Inclusion Countries =
CALCULATE(
    COUNTROWS(findex_indicators),
    findex_indicators[survey_year] = 2021,
    findex_indicators[account_ownership_pct] >= 80
)
```

---

### Page 2 — Key Drivers

```dax
-- % of variance explained label (hard-coded from model output — update with your R²)
R Squared Label =
"Internet & GDP explain " & FORMAT(0.71, "0%") & " of global variation"

-- Highlight countries above global average (for conditional table formatting)
Above Global Avg =
IF(
    findex_indicators[account_ownership_pct]
        > [Global Avg Account Ownership],
    "Above Average",
    "Below Average"
)
```

---

### Page 3 — Mobile Money Story

```dax
-- Mobile share of total account holders (how dominant mobile money is)
Mobile Share of Accounts =
DIVIDE(
    AVERAGE(findex_indicators[mobile_money_pct]),
    AVERAGE(findex_indicators[account_ownership_pct]),
    0
)

-- Leapfrog flag — mobile money > traditional accounts
Leapfrog Economy =
IF(
    AVERAGE(findex_indicators[mobile_money_pct])
        > AVERAGE(findex_indicators[account_ownership_pct]),
    "Leapfrog",
    "Traditional"
)

-- Year-on-year change (requires 2017 and 2021 rows in context)
-- Use this in a matrix with survey_year as rows
Account Ownership Change =
VAR CurrentValue = AVERAGE(findex_indicators[account_ownership_pct])
VAR PriorYear =
    CALCULATE(
        AVERAGE(findex_indicators[account_ownership_pct]),
        FILTER(
            ALL(findex_indicators),
            findex_indicators[country_code] = MAX(findex_indicators[country_code])
                && findex_indicators[survey_year]
                    = MAX(findex_indicators[survey_year]) - 4  -- Findex gaps are 3–4 yrs
        )
    )
RETURN
IF(ISBLANK(PriorYear), BLANK(), CurrentValue - PriorYear)
```

---

### Page 4 — Gender Gap

```dax
-- Per-country gender gap (used in bar chart and map)
Gender Gap Pct =
AVERAGEX(
    findex_indicators,
    findex_indicators[account_male_pct] - findex_indicators[account_female_pct]
)

-- Count of countries with gap > 10 ppt
Countries With Large Gender Gap =
CALCULATE(
    COUNTROWS(findex_indicators),
    findex_indicators[survey_year] = 2021,
    findex_indicators[account_male_pct] - findex_indicators[account_female_pct] > 10
)
```

---

## Conditional Formatting Setup

For the **account ownership map** gradient:
- Field: `account_ownership_pct`
- Format by: Field value
- Minimum: 0 (dark red), Maximum: 100 (dark green)
- Middle: 50 (yellow)

For the **gender gap bar chart**:
- Add a measure `IF([Gender Gap Pct] > 15, "High", IF([Gender Gap Pct] > 5, "Medium", "Low"))`
- Use this as the colour axis with a Red–Yellow–Green diverging palette

---

## Interview Tip

When asked about your Power BI work, say:
> "I wrote custom DAX measures rather than just using implicit aggregations — for example, a measure that calculates the year-on-year change in account ownership across survey waves using CALCULATE and FILTER, and a leapfrog flag that identifies markets where mobile money penetration exceeds traditional account ownership."

That one sentence demonstrates you understand DAX context, CALCULATE, and can build analytical logic — not just drag fields.
