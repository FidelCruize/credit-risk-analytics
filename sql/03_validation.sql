/* ============================================================
   p01 Credit Risk (Nova Bank): validation
   Every check returns expected vs actual and PASS / FAIL.
   Read only. Safe to re-run.
   ============================================================ */

USE PortfolioDB;
SET NOCOUNT ON;

DECLARE @raw_rows INT, @stg_rows INT, @fact_rows INT;
DECLARE @raw_def DECIMAL(9,6), @fact_def DECIMAL(9,6);
DECLARE @raw_amt DECIMAL(18,2), @stg_amt DECIMAL(18,2), @fact_amt DECIMAL(18,2);

SELECT @raw_rows = COUNT(*),
       @raw_def  = AVG(CAST(TRY_CAST(loan_status AS INT) AS DECIMAL(9,6))),
       @raw_amt  = SUM(TRY_CAST(loan_amnt AS DECIMAL(18,2)))
FROM p01.raw_credit_risk_dataset_onyx_data_september_25_credit_risk_data;

SELECT @stg_rows = COUNT(*), @stg_amt = SUM(loan_amount) FROM p01.stg_loans;

SELECT @fact_rows = COUNT(*),
       @fact_def  = AVG(CAST(is_default AS DECIMAL(9,6))),
       @fact_amt  = SUM(loan_amount)
FROM p01.fact_loan;

/* 1. Reconciliation raw vs stg vs fact */
SELECT 'row count'               AS check_name,
       CAST(@raw_rows AS VARCHAR(30)) AS raw_value,
       CAST(@stg_rows AS VARCHAR(30)) AS stg_value,
       CAST(@fact_rows AS VARCHAR(30)) AS fact_value,
       CASE WHEN @raw_rows = 32581 AND @stg_rows = @raw_rows AND @fact_rows = @raw_rows
            THEN 'PASS' ELSE 'FAIL' END AS result
UNION ALL
SELECT 'default rate %',
       CAST(CAST(@raw_def * 100 AS DECIMAL(6,2)) AS VARCHAR(30)),
       '',
       CAST(CAST(@fact_def * 100 AS DECIMAL(6,2)) AS VARCHAR(30)),
       CASE WHEN @raw_def = @fact_def THEN 'PASS' ELSE 'FAIL' END
UNION ALL
SELECT 'total loan amount',
       CAST(@raw_amt AS VARCHAR(30)),
       CAST(@stg_amt AS VARCHAR(30)),
       CAST(@fact_amt AS VARCHAR(30)),
       CASE WHEN @raw_amt = @stg_amt AND @raw_amt = @fact_amt THEN 'PASS' ELSE 'FAIL' END;

/* 2. Orphan keys (fact rows with no dimension row) and dimension key uniqueness */
SELECT 'orphan borrower_key' AS check_name, COUNT(*) AS bad_rows,
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END AS result
FROM p01.fact_loan f LEFT JOIN p01.dim_borrower d ON d.borrower_key = f.borrower_key
WHERE d.borrower_key IS NULL
UNION ALL
SELECT 'orphan geography_key', COUNT(*), CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END
FROM p01.fact_loan f LEFT JOIN p01.dim_geography d ON d.geography_key = f.geography_key
WHERE d.geography_key IS NULL
UNION ALL
SELECT 'orphan loan_product_key', COUNT(*), CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END
FROM p01.fact_loan f LEFT JOIN p01.dim_loan_product d ON d.loan_product_key = f.loan_product_key
WHERE d.loan_product_key IS NULL
UNION ALL
SELECT 'duplicate borrower_key', COUNT(*) - COUNT(DISTINCT borrower_key),
       CASE WHEN COUNT(*) = COUNT(DISTINCT borrower_key) THEN 'PASS' ELSE 'FAIL' END
FROM p01.dim_borrower
UNION ALL
SELECT 'duplicate geography_key', COUNT(*) - COUNT(DISTINCT geography_key),
       CASE WHEN COUNT(*) = COUNT(DISTINCT geography_key) THEN 'PASS' ELSE 'FAIL' END
FROM p01.dim_geography
UNION ALL
SELECT 'duplicate loan_product_key', COUNT(*) - COUNT(DISTINCT loan_product_key),
       CASE WHEN COUNT(*) = COUNT(DISTINCT loan_product_key) THEN 'PASS' ELSE 'FAIL' END
FROM p01.dim_loan_product
UNION ALL
SELECT 'duplicate loan_id in fact', COUNT(*) - COUNT(DISTINCT loan_id),
       CASE WHEN COUNT(*) = COUNT(DISTINCT loan_id) THEN 'PASS' ELSE 'FAIL' END
FROM p01.fact_loan;

/* 3. Cast failures: raw value present but typed value NULL (must be 0, except rule-based NULLs) */
SELECT 'cast failures (all typed columns)' AS check_name,
       SUM(CASE WHEN r.person_income <> ''        AND s.person_income IS NULL THEN 1 ELSE 0 END)
     + SUM(CASE WHEN r.person_age <> ''           AND s.person_age_raw IS NULL THEN 1 ELSE 0 END)
     + SUM(CASE WHEN r.person_emp_length <> ''    AND s.emp_length_raw IS NULL THEN 1 ELSE 0 END)
     + SUM(CASE WHEN r.loan_amnt <> ''            AND s.loan_amount IS NULL THEN 1 ELSE 0 END)
     + SUM(CASE WHEN r.loan_int_rate <> ''        AND s.loan_int_rate IS NULL THEN 1 ELSE 0 END)
     + SUM(CASE WHEN r.loan_status <> ''          AND s.is_default IS NULL THEN 1 ELSE 0 END)
     + SUM(CASE WHEN r.loan_percent_income <> ''  AND s.loan_percent_income IS NULL THEN 1 ELSE 0 END)
     + SUM(CASE WHEN r.cb_person_default_on_file <> '' AND s.has_prior_default IS NULL THEN 1 ELSE 0 END)
     + SUM(CASE WHEN r.cb_person_cred_hist_length <> '' AND s.credit_history_years IS NULL THEN 1 ELSE 0 END)
     + SUM(CASE WHEN r.city_latitude <> ''        AND s.city_latitude IS NULL THEN 1 ELSE 0 END)
     + SUM(CASE WHEN r.city_longitude <> ''       AND s.city_longitude IS NULL THEN 1 ELSE 0 END)
     + SUM(CASE WHEN r.loan_term_months <> ''     AND s.loan_term_months IS NULL THEN 1 ELSE 0 END)
     + SUM(CASE WHEN r.loan_to_income_ratio <> '' AND s.loan_to_income_ratio IS NULL THEN 1 ELSE 0 END)
     + SUM(CASE WHEN r.other_debt <> ''           AND s.other_debt IS NULL THEN 1 ELSE 0 END)
     + SUM(CASE WHEN r.debt_to_income_ratio <> '' AND s.debt_to_income_ratio IS NULL THEN 1 ELSE 0 END)
     + SUM(CASE WHEN r.open_accounts <> ''        AND s.open_accounts IS NULL THEN 1 ELSE 0 END)
     + SUM(CASE WHEN r.credit_utilization_ratio <> '' AND s.credit_utilization_ratio IS NULL THEN 1 ELSE 0 END)
     + SUM(CASE WHEN r.past_delinquencies <> ''   AND s.past_delinquencies IS NULL THEN 1 ELSE 0 END)
       AS bad_values
FROM p01.raw_credit_risk_dataset_onyx_data_september_25_credit_risk_data r
JOIN p01.stg_loans s ON s.client_id = LTRIM(RTRIM(r.client_id));

/* 4. Unmapped category labels (would show up as the raw upper case code) */
SELECT 'unmapped labels' AS check_name, COUNT(*) AS bad_rows,
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END AS result
FROM p01.stg_loans
WHERE home_ownership NOT IN ('Rent', 'Own', 'Mortgage', 'Other')
   OR loan_intent NOT IN ('Education', 'Medical', 'Venture', 'Personal', 'Debt Consolidation', 'Home Improvement')
   OR loan_grade NOT IN ('A', 'B', 'C', 'D', 'E', 'F', 'G')
   OR has_prior_default IS NULL;

/* 5. Data quality flag counts (for docs/data_audit.md) */
SELECT
    SUM(flag_age_invalid)            AS flag_age_invalid,
    SUM(flag_emp_length_invalid)     AS flag_emp_length_invalid,
    SUM(flag_emp_length_missing)     AS flag_emp_length_missing,
    SUM(flag_income_outlier)         AS flag_income_outlier,
    SUM(flag_int_rate_missing)       AS flag_int_rate_missing,
    SUM(flag_unemployed_with_tenure) AS flag_unemployed_with_tenure,
    SUM(flag_lpi_rounding_mismatch)  AS flag_lpi_rounding_mismatch,
    SUM(dq_flag)                     AS rows_with_any_flag,
    SUM(1 - dq_flag)                 AS clean_rows
FROM p01.stg_loans;
