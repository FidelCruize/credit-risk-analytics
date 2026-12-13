/* ============================================================
   p01 Credit Risk (Nova Bank): star schema views
   Source : p01.stg_loans

   Grain
     fact_loan            one row per loan (one loan per client, 32,581 rows)
     dim_borrower         one row per client (demographics, employment, credit bureau)
     dim_geography        one row per city (18 cities, 9 states, 3 countries)
     dim_loan_product     one row per intent x grade x term combination that exists in the data

   No dim_date: the source has no date column (no origination or default date).

   Surrogate keys are built with DENSE_RANK / ROW_NUMBER inside the dimension views.
   The fact gets its keys by joining to the dimensions on the natural attributes,
   so every fact key is guaranteed to exist in its dimension (checked in 03_validation.sql).
   Safe to re-run.
   ============================================================ */

USE PortfolioDB;
GO

/* ---------- dim_geography ---------- */
CREATE OR ALTER VIEW p01.dim_geography
AS
SELECT
    DENSE_RANK() OVER (ORDER BY g.country, g.state, g.city) AS geography_key,
    g.country,
    g.state,
    g.city,
    g.city_latitude,
    g.city_longitude
FROM (
    SELECT country, state, city,
           MAX(city_latitude)  AS city_latitude,
           MAX(city_longitude) AS city_longitude
    FROM p01.stg_loans
    GROUP BY country, state, city
) AS g;
GO

/* ---------- dim_loan_product ---------- */
CREATE OR ALTER VIEW p01.dim_loan_product
AS
SELECT
    DENSE_RANK() OVER (ORDER BY p.loan_intent, p.loan_grade, p.loan_term_months) AS loan_product_key,
    p.loan_intent,
    p.loan_grade,
    CASE p.loan_grade
        WHEN 'A' THEN 1 WHEN 'B' THEN 2 WHEN 'C' THEN 3 WHEN 'D' THEN 4
        WHEN 'E' THEN 5 WHEN 'F' THEN 6 WHEN 'G' THEN 7 ELSE 99
    END                                         AS loan_grade_sort,
    CASE
        WHEN p.loan_grade IN ('A', 'B') THEN 'Prime (A-B)'
        WHEN p.loan_grade = 'C'         THEN 'Near prime (C)'
        WHEN p.loan_grade IN ('D', 'E') THEN 'Subprime (D-E)'
        ELSE 'Deep subprime (F-G)'
    END                                         AS grade_tier,
    p.loan_term_months,
    CAST(p.loan_term_months AS VARCHAR(3)) + ' months' AS loan_term_label
FROM (
    SELECT DISTINCT loan_intent, loan_grade, loan_term_months
    FROM p01.stg_loans
) AS p;
GO

/* ---------- dim_borrower ---------- */
CREATE OR ALTER VIEW p01.dim_borrower
AS
SELECT
    ROW_NUMBER() OVER (ORDER BY s.client_id) AS borrower_key,
    s.client_id,
    s.person_age,
    s.age_band,
    s.age_band_sort,
    s.gender,
    s.marital_status,
    s.education_level,
    s.home_ownership,
    s.employment_type,
    s.emp_length_years,
    s.income_band,
    s.income_band_sort,
    CASE s.has_prior_default WHEN 1 THEN 'Yes' WHEN 0 THEN 'No' END AS prior_default_on_file,
    s.credit_history_years,
    s.credit_history_band,
    s.dq_flag
FROM p01.stg_loans AS s;
GO

/* ---------- fact_loan ---------- */
CREATE OR ALTER VIEW p01.fact_loan
AS
SELECT
    b.borrower_key,
    g.geography_key,
    p.loan_product_key,
    s.client_id                    AS loan_id,      /* degenerate key: one loan per client */

    /* measures */
    s.loan_amount,
    s.loan_int_rate,
    s.person_income,
    s.loan_to_income_ratio,
    s.loan_percent_income,
    s.other_debt,
    s.debt_to_income_ratio,
    s.credit_utilization_ratio,
    s.open_accounts,
    s.past_delinquencies,
    s.is_default,
    CASE WHEN s.is_default = 1 THEN s.loan_amount ELSE 0 END AS defaulted_amount,

    /* loan level bands for slicing */
    s.loan_amount_band,
    s.loan_amount_band_sort,
    s.int_rate_band,
    s.int_rate_band_sort,
    s.lti_band,
    s.dti_band,

    /* data quality */
    s.flag_age_invalid,
    s.flag_emp_length_invalid,
    s.flag_emp_length_missing,
    s.flag_income_outlier,
    s.flag_int_rate_missing,
    s.flag_unemployed_with_tenure,
    s.flag_lpi_rounding_mismatch,
    s.dq_flag_count,
    s.dq_flag
FROM p01.stg_loans AS s
JOIN p01.dim_borrower     AS b ON b.client_id = s.client_id
JOIN p01.dim_geography    AS g ON g.country = s.country AND g.state = s.state AND g.city = s.city
JOIN p01.dim_loan_product AS p ON p.loan_intent = s.loan_intent
                              AND p.loan_grade = s.loan_grade
                              AND p.loan_term_months = s.loan_term_months;
GO

/* Quick check */
SELECT 'fact_loan' AS view_name, COUNT(*) AS rows_ FROM p01.fact_loan
UNION ALL SELECT 'dim_borrower', COUNT(*) FROM p01.dim_borrower
UNION ALL SELECT 'dim_geography', COUNT(*) FROM p01.dim_geography
UNION ALL SELECT 'dim_loan_product', COUNT(*) FROM p01.dim_loan_product;
