/* ============================================================
   p01 Credit Risk (Nova Bank): staging view
   Source : p01.raw_credit_risk_dataset_onyx_data_september_25_credit_risk_data
   Output : p01.stg_loans  (one row per loan / client, 32,581 rows)

   What this view does
     1. Types every column with TRY_CAST (raw is all text)
     2. Trims text and standardises category labels
     3. Applies the cleaning rules in docs/data_audit.md
     4. Adds data quality flags (1 = issue) and dq_flag_count (0 = clean)
     5. Adds reporting bands (age, income, loan amount, rate, ratios)

   Cleaning rules (assumptions, change them here if the business disagrees)
     R1 person_age > 100                          -> age set to NULL, flag_age_invalid = 1
     R2 emp length > 60 or > (age - 14)           -> emp length set to NULL, flag_emp_length_invalid = 1
     R3 person_income > 1,000,000                 -> kept, flag_income_outlier = 1
     R4 loan_int_rate blank                       -> kept NULL, flag_int_rate_missing = 1
                                                     (imputation by grade happens later in Python)
     R5 person_emp_length blank                   -> kept NULL, flag_emp_length_missing = 1
     R6 Unemployed with emp length > 0            -> kept, read as previous employment,
                                                     flag_unemployed_with_tenure = 1
     R7 loan_percent_income vs amount / income    -> loan_to_income_ratio is the trusted ratio;
                                                     rounding mismatches flagged, not changed
   Safe to re-run.
   ============================================================ */

USE PortfolioDB;
GO

CREATE OR ALTER VIEW p01.stg_loans
AS
WITH typed AS (
    SELECT
        LTRIM(RTRIM(r.client_id))                                          AS client_id,
        TRY_CAST(NULLIF(LTRIM(RTRIM(r.person_age)), '')            AS INT)            AS person_age_raw,
        TRY_CAST(NULLIF(LTRIM(RTRIM(r.person_income)), '')         AS DECIMAL(12,2))  AS person_income,
        UPPER(LTRIM(RTRIM(r.person_home_ownership)))                       AS home_ownership_code,
        TRY_CAST(NULLIF(LTRIM(RTRIM(r.person_emp_length)), '')     AS DECIMAL(5,1))   AS emp_length_raw,
        UPPER(LTRIM(RTRIM(r.loan_intent)))                                 AS loan_intent_code,
        UPPER(LTRIM(RTRIM(r.loan_grade)))                                  AS loan_grade,
        TRY_CAST(NULLIF(LTRIM(RTRIM(r.loan_amnt)), '')             AS DECIMAL(12,2))  AS loan_amount,
        TRY_CAST(NULLIF(LTRIM(RTRIM(r.loan_int_rate)), '')         AS DECIMAL(5,2))   AS loan_int_rate,
        TRY_CAST(NULLIF(LTRIM(RTRIM(r.loan_status)), '')           AS TINYINT)        AS is_default,
        TRY_CAST(NULLIF(LTRIM(RTRIM(r.loan_percent_income)), '')   AS DECIMAL(5,2))   AS loan_percent_income,
        CASE UPPER(LTRIM(RTRIM(r.cb_person_default_on_file))) WHEN 'Y' THEN 1 WHEN 'N' THEN 0 END
                                                                           AS has_prior_default,
        TRY_CAST(NULLIF(LTRIM(RTRIM(r.cb_person_cred_hist_length)), '') AS INT)       AS credit_history_years,
        LTRIM(RTRIM(r.gender))                                             AS gender,
        LTRIM(RTRIM(r.marital_status))                                     AS marital_status,
        LTRIM(RTRIM(r.education_level))                                    AS education_level,
        LTRIM(RTRIM(r.country))                                            AS country,
        LTRIM(RTRIM(r.state))                                              AS state_code,
        LTRIM(RTRIM(r.city))                                               AS city,
        TRY_CAST(NULLIF(LTRIM(RTRIM(r.city_latitude)), '')         AS DECIMAL(9,6))   AS city_latitude,
        TRY_CAST(NULLIF(LTRIM(RTRIM(r.city_longitude)), '')        AS DECIMAL(9,6))   AS city_longitude,
        LTRIM(RTRIM(r.employment_type))                                    AS employment_type,
        TRY_CAST(NULLIF(LTRIM(RTRIM(r.loan_term_months)), '')      AS INT)            AS loan_term_months,
        TRY_CAST(NULLIF(LTRIM(RTRIM(r.loan_to_income_ratio)), '')  AS DECIMAL(12,6))  AS loan_to_income_ratio,
        TRY_CAST(NULLIF(LTRIM(RTRIM(r.other_debt)), '')            AS DECIMAL(14,2))  AS other_debt,
        TRY_CAST(NULLIF(LTRIM(RTRIM(r.debt_to_income_ratio)), '')  AS DECIMAL(12,6))  AS debt_to_income_ratio,
        TRY_CAST(NULLIF(LTRIM(RTRIM(r.open_accounts)), '')         AS INT)            AS open_accounts,
        TRY_CAST(NULLIF(LTRIM(RTRIM(r.credit_utilization_ratio)), '') AS DECIMAL(9,6)) AS credit_utilization_ratio,
        TRY_CAST(NULLIF(LTRIM(RTRIM(r.past_delinquencies)), '')    AS INT)            AS past_delinquencies
    FROM p01.raw_credit_risk_dataset_onyx_data_september_25_credit_risk_data AS r
),
flagged AS (
    SELECT
        t.*,
        CASE WHEN t.person_age_raw > 100 THEN 1 ELSE 0 END                             AS flag_age_invalid,
        CASE WHEN t.emp_length_raw > 60 OR t.emp_length_raw > t.person_age_raw - 14
             THEN 1 ELSE 0 END                                                         AS flag_emp_length_invalid,
        CASE WHEN t.emp_length_raw IS NULL THEN 1 ELSE 0 END                           AS flag_emp_length_missing,
        CASE WHEN t.person_income > 1000000 THEN 1 ELSE 0 END                          AS flag_income_outlier,
        CASE WHEN t.loan_int_rate IS NULL THEN 1 ELSE 0 END                            AS flag_int_rate_missing,
        CASE WHEN t.employment_type = 'Unemployed' AND t.emp_length_raw > 0
             THEN 1 ELSE 0 END                                                         AS flag_unemployed_with_tenure,
        CASE WHEN t.person_income > 0
              AND ABS(t.loan_percent_income - ROUND(t.loan_amount / t.person_income, 2)) > 0.011
             THEN 1 ELSE 0 END                                                         AS flag_lpi_rounding_mismatch
    FROM typed AS t
),
cleaned AS (
    SELECT
        f.*,
        CASE WHEN f.flag_age_invalid = 1 THEN NULL ELSE f.person_age_raw END          AS person_age,
        CASE WHEN f.flag_emp_length_invalid = 1 THEN NULL ELSE f.emp_length_raw END   AS emp_length_years
    FROM flagged AS f
)
SELECT
    /* identifiers */
    c.client_id,

    /* borrower */
    c.person_age,
    c.person_age_raw,
    CASE
        WHEN c.person_age IS NULL THEN 'Unknown'
        WHEN c.person_age < 25 THEN '20-24'
        WHEN c.person_age < 30 THEN '25-29'
        WHEN c.person_age < 35 THEN '30-34'
        WHEN c.person_age < 45 THEN '35-44'
        WHEN c.person_age < 55 THEN '45-54'
        ELSE '55+'
    END                                                                AS age_band,
    CASE
        WHEN c.person_age IS NULL THEN 99
        WHEN c.person_age < 25 THEN 1
        WHEN c.person_age < 30 THEN 2
        WHEN c.person_age < 35 THEN 3
        WHEN c.person_age < 45 THEN 4
        WHEN c.person_age < 55 THEN 5
        ELSE 6
    END                                                                AS age_band_sort,
    c.gender,
    c.marital_status,
    c.education_level,
    CASE c.home_ownership_code
        WHEN 'RENT' THEN 'Rent' WHEN 'OWN' THEN 'Own'
        WHEN 'MORTGAGE' THEN 'Mortgage' WHEN 'OTHER' THEN 'Other'
        ELSE c.home_ownership_code
    END                                                                AS home_ownership,
    c.employment_type,
    c.emp_length_years,
    c.emp_length_raw,
    c.person_income,
    CASE
        WHEN c.person_income IS NULL THEN 'Unknown'
        WHEN c.person_income < 25000  THEN 'Under 25K'
        WHEN c.person_income < 50000  THEN '25K-50K'
        WHEN c.person_income < 75000  THEN '50K-75K'
        WHEN c.person_income < 100000 THEN '75K-100K'
        WHEN c.person_income < 150000 THEN '100K-150K'
        ELSE '150K+'
    END                                                                AS income_band,
    CASE
        WHEN c.person_income IS NULL THEN 99
        WHEN c.person_income < 25000  THEN 1
        WHEN c.person_income < 50000  THEN 2
        WHEN c.person_income < 75000  THEN 3
        WHEN c.person_income < 100000 THEN 4
        WHEN c.person_income < 150000 THEN 5
        ELSE 6
    END                                                                AS income_band_sort,

    /* credit bureau */
    c.has_prior_default,
    c.credit_history_years,
    CASE
        WHEN c.credit_history_years IS NULL THEN 'Unknown'
        WHEN c.credit_history_years <= 4  THEN '2-4 yrs'
        WHEN c.credit_history_years <= 9  THEN '5-9 yrs'
        WHEN c.credit_history_years <= 14 THEN '10-14 yrs'
        ELSE '15+ yrs'
    END                                                                AS credit_history_band,
    c.open_accounts,
    c.past_delinquencies,
    c.credit_utilization_ratio,
    c.other_debt,
    c.debt_to_income_ratio,
    CASE
        WHEN c.debt_to_income_ratio IS NULL THEN 'Unknown'
        WHEN c.debt_to_income_ratio < 0.20 THEN 'Under 20%'
        WHEN c.debt_to_income_ratio < 0.40 THEN '20-40%'
        WHEN c.debt_to_income_ratio < 0.60 THEN '40-60%'
        WHEN c.debt_to_income_ratio < 0.80 THEN '60-80%'
        ELSE '80%+'
    END                                                                AS dti_band,

    /* loan */
    CASE c.loan_intent_code
        WHEN 'EDUCATION' THEN 'Education'
        WHEN 'MEDICAL' THEN 'Medical'
        WHEN 'VENTURE' THEN 'Venture'
        WHEN 'PERSONAL' THEN 'Personal'
        WHEN 'DEBTCONSOLIDATION' THEN 'Debt Consolidation'
        WHEN 'HOMEIMPROVEMENT' THEN 'Home Improvement'
        ELSE c.loan_intent_code
    END                                                                AS loan_intent,
    c.loan_grade,
    c.loan_term_months,
    c.loan_amount,
    CASE
        WHEN c.loan_amount IS NULL THEN 'Unknown'
        WHEN c.loan_amount < 5000  THEN 'Under 5K'
        WHEN c.loan_amount < 10000 THEN '5K-10K'
        WHEN c.loan_amount < 15000 THEN '10K-15K'
        WHEN c.loan_amount < 20000 THEN '15K-20K'
        ELSE '20K+'
    END                                                                AS loan_amount_band,
    CASE
        WHEN c.loan_amount IS NULL THEN 99
        WHEN c.loan_amount < 5000  THEN 1
        WHEN c.loan_amount < 10000 THEN 2
        WHEN c.loan_amount < 15000 THEN 3
        WHEN c.loan_amount < 20000 THEN 4
        ELSE 5
    END                                                                AS loan_amount_band_sort,
    c.loan_int_rate,
    CASE
        WHEN c.loan_int_rate IS NULL THEN 'Missing'
        WHEN c.loan_int_rate < 8  THEN 'Under 8%'
        WHEN c.loan_int_rate < 11 THEN '8-11%'
        WHEN c.loan_int_rate < 14 THEN '11-14%'
        WHEN c.loan_int_rate < 17 THEN '14-17%'
        ELSE '17%+'
    END                                                                AS int_rate_band,
    CASE
        WHEN c.loan_int_rate IS NULL THEN 99
        WHEN c.loan_int_rate < 8  THEN 1
        WHEN c.loan_int_rate < 11 THEN 2
        WHEN c.loan_int_rate < 14 THEN 3
        WHEN c.loan_int_rate < 17 THEN 4
        ELSE 5
    END                                                                AS int_rate_band_sort,
    c.loan_to_income_ratio,
    CASE
        WHEN c.loan_to_income_ratio IS NULL THEN 'Unknown'
        WHEN c.loan_to_income_ratio < 0.10 THEN 'Under 10%'
        WHEN c.loan_to_income_ratio < 0.20 THEN '10-20%'
        WHEN c.loan_to_income_ratio < 0.30 THEN '20-30%'
        WHEN c.loan_to_income_ratio < 0.40 THEN '30-40%'
        ELSE '40%+'
    END                                                                AS lti_band,
    c.loan_percent_income,
    c.is_default,

    /* geography */
    c.country,
    CASE c.state_code WHEN 'BC' THEN 'British Columbia' ELSE c.state_code END AS state,
    c.city,
    c.city_latitude,
    c.city_longitude,

    /* data quality */
    c.flag_age_invalid,
    c.flag_emp_length_invalid,
    c.flag_emp_length_missing,
    c.flag_income_outlier,
    c.flag_int_rate_missing,
    c.flag_unemployed_with_tenure,
    c.flag_lpi_rounding_mismatch,
    c.flag_age_invalid + c.flag_emp_length_invalid + c.flag_emp_length_missing
      + c.flag_income_outlier + c.flag_int_rate_missing
      + c.flag_unemployed_with_tenure + c.flag_lpi_rounding_mismatch  AS dq_flag_count,
    CASE WHEN c.flag_age_invalid + c.flag_emp_length_invalid + c.flag_emp_length_missing
              + c.flag_income_outlier + c.flag_int_rate_missing
              + c.flag_unemployed_with_tenure + c.flag_lpi_rounding_mismatch = 0
         THEN 0 ELSE 1 END                                             AS dq_flag
FROM cleaned AS c;
GO

/* Quick check */
SELECT COUNT(*) AS stg_rows, SUM(dq_flag) AS rows_with_any_flag FROM p01.stg_loans;
