/* ============================================================
   p01 Credit Risk (Nova Bank): business questions in SQL
   One query per question in the challenge brief.
   The same numbers appear in the Power BI report, so this file
   is also a cross-check of the DAX measures.
   Read only. Safe to re-run.
   ============================================================ */

USE PortfolioDB;
SET NOCOUNT ON;

/* ---------- Q0: The book at a glance ---------- */
SELECT
    COUNT(*)                                        AS loans,
    SUM(f.is_default)                               AS defaults,
    CAST(AVG(CAST(f.is_default AS FLOAT)) * 100 AS DECIMAL(5,2)) AS default_rate_pct,
    SUM(f.loan_amount)                              AS total_lent_usd,
    SUM(f.defaulted_amount)                         AS defaulted_amount_usd,
    CAST(SUM(f.defaulted_amount) * 100.0 / SUM(f.loan_amount) AS DECIMAL(5,2)) AS defaulted_share_pct
FROM p01.fact_loan AS f;

/* ---------- Q1: Which types of borrowers are more likely to default? (top 10 segments, min 300 loans) ---------- */
SELECT TOP 10
    p.loan_grade,
    b.home_ownership,
    f.lti_band,
    COUNT(*)                                        AS loans,
    CAST(AVG(CAST(f.is_default AS FLOAT)) * 100 AS DECIMAL(5,1)) AS default_rate_pct
FROM p01.fact_loan AS f
JOIN p01.dim_borrower     AS b ON b.borrower_key = f.borrower_key
JOIN p01.dim_loan_product AS p ON p.loan_product_key = f.loan_product_key
GROUP BY p.loan_grade, b.home_ownership, f.lti_band
HAVING COUNT(*) >= 300
ORDER BY default_rate_pct DESC;

/* ---------- Q2: Do certain loan purposes carry more risk? ---------- */
SELECT
    p.loan_intent,
    COUNT(*)                                        AS loans,
    CAST(AVG(CAST(f.is_default AS FLOAT)) * 100 AS DECIMAL(5,1)) AS default_rate_pct
FROM p01.fact_loan AS f
JOIN p01.dim_loan_product AS p ON p.loan_product_key = f.loan_product_key
GROUP BY p.loan_intent
ORDER BY default_rate_pct DESC;

/* ---------- Q3a: Loan-to-income vs repayment ---------- */
SELECT
    f.lti_band,
    COUNT(*)                                        AS loans,
    CAST(AVG(CAST(f.is_default AS FLOAT)) * 100 AS DECIMAL(5,1)) AS default_rate_pct
FROM p01.fact_loan AS f
GROUP BY f.lti_band
ORDER BY MIN(f.loan_to_income_ratio);

/* ---------- Q3b: Debt-to-income vs repayment (debt fields are simulated in the source) ---------- */
SELECT
    f.dti_band,
    COUNT(*)                                        AS loans,
    CAST(AVG(CAST(f.is_default AS FLOAT)) * 100 AS DECIMAL(5,1)) AS default_rate_pct
FROM p01.fact_loan AS f
GROUP BY f.dti_band
ORDER BY MIN(f.debt_to_income_ratio);

/* ---------- Q4a: Home ownership ---------- */
SELECT
    b.home_ownership,
    COUNT(*)                                        AS loans,
    CAST(AVG(CAST(f.is_default AS FLOAT)) * 100 AS DECIMAL(5,1)) AS default_rate_pct
FROM p01.fact_loan AS f
JOIN p01.dim_borrower AS b ON b.borrower_key = f.borrower_key
GROUP BY b.home_ownership
ORDER BY default_rate_pct DESC;

/* ---------- Q4b: Employment type ---------- */
SELECT
    b.employment_type,
    COUNT(*)                                        AS loans,
    CAST(AVG(CAST(f.is_default AS FLOAT)) * 100 AS DECIMAL(5,1)) AS default_rate_pct
FROM p01.fact_loan AS f
JOIN p01.dim_borrower AS b ON b.borrower_key = f.borrower_key
GROUP BY b.employment_type
ORDER BY default_rate_pct DESC;

/* ---------- Q5a: Prior default on file ---------- */
SELECT
    b.prior_default_on_file,
    COUNT(*)                                        AS loans,
    CAST(AVG(CAST(f.is_default AS FLOAT)) * 100 AS DECIMAL(5,1)) AS default_rate_pct
FROM p01.fact_loan AS f
JOIN p01.dim_borrower AS b ON b.borrower_key = f.borrower_key
GROUP BY b.prior_default_on_file
ORDER BY default_rate_pct DESC;

/* ---------- Q5b: Credit history length ---------- */
SELECT
    b.credit_history_band,
    COUNT(*)                                        AS loans,
    CAST(AVG(CAST(f.is_default AS FLOAT)) * 100 AS DECIMAL(5,1)) AS default_rate_pct
FROM p01.fact_loan AS f
JOIN p01.dim_borrower AS b ON b.borrower_key = f.borrower_key
GROUP BY b.credit_history_band
ORDER BY MIN(b.credit_history_years);

/* ---------- Q6: USA vs UK vs Canada ---------- */
SELECT
    g.country,
    COUNT(*)                                        AS loans,
    SUM(f.loan_amount)                              AS total_lent_usd,
    CAST(AVG(CAST(f.is_default AS FLOAT)) * 100 AS DECIMAL(5,1)) AS default_rate_pct,
    CAST(AVG(f.loan_int_rate) AS DECIMAL(5,2))      AS avg_interest_rate_pct
FROM p01.fact_loan AS f
JOIN p01.dim_geography AS g ON g.geography_key = f.geography_key
GROUP BY g.country
ORDER BY g.country;

/* ---------- Q7a: Loan grade ---------- */
SELECT
    p.loan_grade,
    COUNT(*)                                        AS loans,
    CAST(AVG(CAST(f.is_default AS FLOAT)) * 100 AS DECIMAL(5,1)) AS default_rate_pct,
    CAST(AVG(f.loan_int_rate) AS DECIMAL(5,2))      AS avg_interest_rate_pct
FROM p01.fact_loan AS f
JOIN p01.dim_loan_product AS p ON p.loan_product_key = f.loan_product_key
GROUP BY p.loan_grade
ORDER BY p.loan_grade;

/* ---------- Q7b: Loan term ---------- */
SELECT
    p.loan_term_label,
    COUNT(*)                                        AS loans,
    CAST(AVG(CAST(f.is_default AS FLOAT)) * 100 AS DECIMAL(5,1)) AS default_rate_pct
FROM p01.fact_loan AS f
JOIN p01.dim_loan_product AS p ON p.loan_product_key = f.loan_product_key
GROUP BY p.loan_term_label, p.loan_term_months
ORDER BY p.loan_term_months;

/* ---------- Q8: Safe vs risky groups: model risk deciles ---------- */
SELECT
    m.risk_decile,
    COUNT(*)                                        AS loans,
    CAST(AVG(m.pd_score) * 100 AS DECIMAL(5,1))     AS avg_predicted_pd_pct,
    CAST(AVG(CAST(f.is_default AS FLOAT)) * 100 AS DECIMAL(5,1)) AS actual_default_rate_pct
FROM p01.fact_loan AS f
JOIN p01.model_scores AS m ON m.client_id = f.loan_id
GROUP BY m.risk_decile
ORDER BY m.risk_decile;

/* ---------- Policy: approve only loans with predicted PD at or below 50% (same rule as the DAX) ---------- */
DECLARE @cutoff FLOAT = 0.50;
SELECT
    @cutoff * 100                                                       AS cutoff_pct,
    CAST(AVG(CASE WHEN m.pd_score <= @cutoff THEN 1.0 ELSE 0 END) * 100 AS DECIMAL(5,1)) AS approval_rate_pct,
    SUM(CASE WHEN m.pd_score > @cutoff AND f.is_default = 1 THEN 1 ELSE 0 END)     AS defaults_avoided,
    CAST(SUM(CASE WHEN m.pd_score > @cutoff AND f.is_default = 1 THEN 1.0 ELSE 0 END) * 100
         / SUM(f.is_default) AS DECIMAL(5,1))                                      AS share_of_defaults_avoided_pct,
    CAST(SUM(CASE WHEN m.pd_score <= @cutoff AND f.is_default = 1 THEN 1.0 ELSE 0 END) * 100
         / SUM(CASE WHEN m.pd_score <= @cutoff THEN 1 ELSE 0 END) AS DECIMAL(5,1))    AS approved_default_rate_pct,
    SUM(CASE WHEN m.pd_score > @cutoff AND f.is_default = 0 THEN 1 ELSE 0 END)     AS good_loans_declined,
    SUM(CASE WHEN m.pd_score <= @cutoff THEN f.loan_amount ELSE 0 END)               AS approved_volume_usd,
    SUM(CASE WHEN m.pd_score > @cutoff THEN f.loan_amount ELSE 0 END)              AS volume_lost_usd
FROM p01.fact_loan AS f
JOIN p01.model_scores AS m ON m.client_id = f.loan_id;
