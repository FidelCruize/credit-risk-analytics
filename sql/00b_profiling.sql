/* =====================================================================
   p01 Credit Risk: data profiling (run after the load, before staging)
   Every column in the raw table is text, so numbers are compared with
   TRY_CAST, and a blank cell is an empty string '' (not NULL).
   The results are recorded in docs/data_audit.md and became the
   cleaning rules in sql/01_staging.sql.
   ===================================================================== */
USE PortfolioDB;
GO

/* 1. Row count and unique clients.
   Result: 32,581 rows and 32,581 clients, so one row per client and loan. */
SELECT COUNT(*) AS total_rows, COUNT(DISTINCT client_id) AS distinct_clients
FROM p01.raw_credit_risk_dataset_onyx_data_september_25_credit_risk_data;

/* 2. Duplicate rows, ignoring the ID (the same loan entered twice).
   Result: 0. */
SELECT COUNT(*) AS duplicate_rows
FROM (
    SELECT person_age, person_income, person_home_ownership, person_emp_length, loan_intent,
           loan_grade, loan_amnt, loan_int_rate, loan_status, loan_percent_income,
           cb_person_default_on_file, cb_person_cred_hist_length, gender, marital_status,
           education_level, country, state, city, employment_type, loan_term_months,
           loan_to_income_ratio, other_debt, debt_to_income_ratio, open_accounts,
           credit_utilization_ratio, past_delinquencies,
           COUNT(*) AS copies
    FROM p01.raw_credit_risk_dataset_onyx_data_september_25_credit_risk_data
    GROUP BY person_age, person_income, person_home_ownership, person_emp_length, loan_intent,
           loan_grade, loan_amnt, loan_int_rate, loan_status, loan_percent_income,
           cb_person_default_on_file, cb_person_cred_hist_length, gender, marital_status,
           education_level, country, state, city, employment_type, loan_term_months,
           loan_to_income_ratio, other_debt, debt_to_income_ratio, open_accounts,
           credit_utilization_ratio, past_delinquencies
    HAVING COUNT(*) > 1
) AS d;

/* 3. Blanks per column.
   Result: employment length 895 (2.7%), interest rate 3,116 (9.6%), others 0. */
SELECT
    SUM(CASE WHEN person_emp_length = '' THEN 1 ELSE 0 END) AS blank_emp_length,
    SUM(CASE WHEN loan_int_rate     = '' THEN 1 ELSE 0 END) AS blank_int_rate,
    SUM(CASE WHEN person_income     = '' THEN 1 ELSE 0 END) AS blank_income,
    SUM(CASE WHEN loan_amnt         = '' THEN 1 ELSE 0 END) AS blank_loan_amount,
    SUM(CASE WHEN loan_status       = '' THEN 1 ELSE 0 END) AS blank_loan_status
FROM p01.raw_credit_risk_dataset_onyx_data_september_25_credit_risk_data;

/* 4. Minimum and maximum, to find impossible values.
   Result: age up to 144, income up to 6,000,000, employment length up to 123 years. */
SELECT
    MIN(TRY_CAST(person_age AS INT))                      AS min_age,
    MAX(TRY_CAST(person_age AS INT))                      AS max_age,
    MIN(TRY_CAST(person_income AS FLOAT))                 AS min_income,
    MAX(TRY_CAST(person_income AS FLOAT))                 AS max_income,
    MAX(TRY_CAST(NULLIF(person_emp_length, '') AS FLOAT)) AS max_emp_length
FROM p01.raw_credit_risk_dataset_onyx_data_september_25_credit_risk_data;

/* 5. Count of each issue (the numbers in docs/data_audit.md).
   Result: age_over_100 5, emp_over_60 2, emp_gt_age_minus_14 2, credhist_gt_age_minus_16 0,
   income_over_1m 9, lpi_mismatch 338, lti_mismatch 0, unemployed_with_emp_len 1,421,
   default rate 21.82%. loan_to_income_ratio matches amount / income on every row,
   loan_percent_income does not, so loan_to_income_ratio is the one used. */
WITH d AS (
    SELECT TRY_CAST(person_age AS INT)                        AS age,
           TRY_CAST(NULLIF(person_emp_length, '') AS FLOAT)   AS emp,
           TRY_CAST(person_income AS FLOAT)                   AS inc,
           TRY_CAST(loan_percent_income AS FLOAT)             AS lpi,
           TRY_CAST(loan_to_income_ratio AS FLOAT)            AS lti,
           TRY_CAST(loan_amnt AS FLOAT)                       AS amt,
           TRY_CAST(cb_person_cred_hist_length AS INT)        AS hist,
           employment_type,
           loan_status
    FROM p01.raw_credit_risk_dataset_onyx_data_september_25_credit_risk_data
)
SELECT
    SUM(CASE WHEN age > 100 THEN 1 ELSE 0 END)                                  AS age_over_100,
    SUM(CASE WHEN emp > 60 THEN 1 ELSE 0 END)                                   AS emp_over_60,
    SUM(CASE WHEN emp > age - 14 THEN 1 ELSE 0 END)                             AS emp_gt_age_minus_14,
    SUM(CASE WHEN hist > age - 16 THEN 1 ELSE 0 END)                            AS credhist_gt_age_minus_16,
    SUM(CASE WHEN inc > 1000000 THEN 1 ELSE 0 END)                              AS income_over_1m,
    SUM(CASE WHEN ABS(lpi - ROUND(amt / inc, 2)) > 0.011 THEN 1 ELSE 0 END)     AS lpi_mismatch,
    SUM(CASE WHEN ABS(lti - amt / inc) > 0.0001 THEN 1 ELSE 0 END)              AS lti_mismatch,
    SUM(CASE WHEN employment_type = 'Unemployed' AND emp > 0 THEN 1 ELSE 0 END) AS unemployed_with_emp_len,
    CAST(AVG(CAST(loan_status AS FLOAT)) * 100 AS DECIMAL(5,2))                 AS default_rate_pct
FROM d;

/* 6. Category values. Swap loan_grade for loan_intent, country, person_home_ownership
   or employment_type. This found upper-case codes (DEBTCONSOLIDATION) and 'BC' next to
   full province names. Result for grade: A 10,777, B 10,451, C 6,458, D 3,626, E 964, F 241, G 64. */
SELECT loan_grade, COUNT(*) AS loans
FROM p01.raw_credit_risk_dataset_onyx_data_september_25_credit_risk_data
GROUP BY loan_grade
ORDER BY loan_grade;

/* 7. Geography. Result: 18 rows (3 countries x 3 states x 2 cities), each city in one state. */
SELECT DISTINCT country, state, city
FROM p01.raw_credit_risk_dataset_onyx_data_september_25_credit_risk_data
ORDER BY country, state, city;
