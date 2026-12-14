/* ============================================================
   p01 Credit Risk (Nova Bank): business questions in SQL
   Only the questions in the challenge brief, in the brief's order:
     Q1 Which types of borrowers are more likely to default?
     Q2 Do certain loan purposes carry more risk?
     Q3 How do loan-to-income and debt-to-income ratios relate to repayment?
     Q4 Does employment type or home ownership make a difference?
     Q5 How do past defaults or longer credit histories affect loan outcomes?
     Q6 Are there clear differences between borrowers in the USA, UK, and Canada?
     Q7 Which loan grades or terms seem safer, and which are riskier?
     Q8 Can groups of borrowers be identified that look "safe" versus "risky"?
   plus the brief's goals on loan size, income and interest rates, and on lending policy.
   Each query has its answer in the comment above it.
   The same numbers appear in the Power BI report, so this file
   is also a cross-check of the DAX measures.
   Read only. Safe to re-run.
   ============================================================ */

USE PortfolioDB;
SET NOCOUNT ON;

/* ---------- Baseline: the whole book (every answer below is compared with this rate)
   Answer: 32,581 loans, 7,108 defaults (21.82%), $312.4M lent, $77.1M of it on loans that defaulted (24.7%). */
SELECT
    COUNT(*)                                        AS loans,
    SUM(f.is_default)                               AS defaults,
    CAST(AVG(CAST(f.is_default AS FLOAT)) * 100 AS DECIMAL(5,2)) AS default_rate_pct,
    SUM(f.loan_amount)                              AS total_lent_usd,
    SUM(f.defaulted_amount)                         AS defaulted_amount_usd,
    CAST(SUM(f.defaulted_amount) * 100.0 / SUM(f.loan_amount) AS DECIMAL(5,2)) AS defaulted_share_pct
FROM p01.fact_loan AS f;

/* ---------- Q1. Which types of borrowers are more likely to default?
   (top 10 grade x home ownership x loan-to-income groups with at least 300 loans)
   Answer: a renter borrowing 30 to 40% of income defaults about 90% of the time, even in grades A to C.
   Grade D renters follow at 66 to 70%. */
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

/* ---------- Q2. Do certain loan purposes (education, medical, personal, debt consolidation) carry more risk?
   Answer: yes. Debt consolidation 28.6%, medical 26.7%, home improvement 26.1% (above the 21.8% average).
   Venture 14.8% and education 17.2% are the safest. */
SELECT
    p.loan_intent,
    COUNT(*)                                        AS loans,
    CAST(AVG(CAST(f.is_default AS FLOAT)) * 100 AS DECIMAL(5,1)) AS default_rate_pct
FROM p01.fact_loan AS f
JOIN p01.dim_loan_product AS p ON p.loan_product_key = f.loan_product_key
GROUP BY p.loan_intent
ORDER BY default_rate_pct DESC;

/* ---------- Q3. How do loan-to-income and debt-to-income ratios relate to repayment?
   (a) Loan-to-income. Answer: 11.5% under 10% of income, a jump at 30% (64.0%), 74.6% at 40%+. */
SELECT
    f.lti_band,
    COUNT(*)                                        AS loans,
    CAST(AVG(CAST(f.is_default AS FLOAT)) * 100 AS DECIMAL(5,1)) AS default_rate_pct
FROM p01.fact_loan AS f
GROUP BY f.lti_band
ORDER BY MIN(f.loan_to_income_ratio);

/* ---------- Q3 (b) Debt-to-income. Answer: the same shape, 11.1% under 20% to 71.8% at 60 to 80%.
   The debt fields are simulated in the source, so treat this as indicative. */
SELECT
    f.dti_band,
    COUNT(*)                                        AS loans,
    CAST(AVG(CAST(f.is_default AS FLOAT)) * 100 AS DECIMAL(5,1)) AS default_rate_pct
FROM p01.fact_loan AS f
GROUP BY f.dti_band
ORDER BY MIN(f.debt_to_income_ratio);

/* ---------- Q4. Does employment type or home ownership make a difference?
   (a) Home ownership. Answer: yes. Rent 31.6%, mortgage 12.6%, own 7.5%. */
SELECT
    b.home_ownership,
    COUNT(*)                                        AS loans,
    CAST(AVG(CAST(f.is_default AS FLOAT)) * 100 AS DECIMAL(5,1)) AS default_rate_pct
FROM p01.fact_loan AS f
JOIN p01.dim_borrower AS b ON b.borrower_key = f.borrower_key
GROUP BY b.home_ownership
ORDER BY default_rate_pct DESC;

/* ---------- Q4 (b) Employment type. Answer: barely. 21.6% (full-time) to 22.7% (unemployed). */
SELECT
    b.employment_type,
    COUNT(*)                                        AS loans,
    CAST(AVG(CAST(f.is_default AS FLOAT)) * 100 AS DECIMAL(5,1)) AS default_rate_pct
FROM p01.fact_loan AS f
JOIN p01.dim_borrower AS b ON b.borrower_key = f.borrower_key
GROUP BY b.employment_type
ORDER BY default_rate_pct DESC;

/* ---------- Q5. How do past defaults or longer credit histories affect loan outcomes?
   (a) Past default on file. Answer: it doubles the risk, 37.8% vs 18.4%. */
SELECT
    b.prior_default_on_file,
    COUNT(*)                                        AS loans,
    CAST(AVG(CAST(f.is_default AS FLOAT)) * 100 AS DECIMAL(5,1)) AS default_rate_pct
FROM p01.fact_loan AS f
JOIN p01.dim_borrower AS b ON b.borrower_key = f.borrower_key
GROUP BY b.prior_default_on_file
ORDER BY default_rate_pct DESC;

/* ---------- Q5 (b) Credit history length. Answer: barely matters, 20.3% to 22.7% across all bands. */
SELECT
    b.credit_history_band,
    COUNT(*)                                        AS loans,
    CAST(AVG(CAST(f.is_default AS FLOAT)) * 100 AS DECIMAL(5,1)) AS default_rate_pct
FROM p01.fact_loan AS f
JOIN p01.dim_borrower AS b ON b.borrower_key = f.borrower_key
GROUP BY b.credit_history_band
ORDER BY MIN(b.credit_history_years);

/* ---------- Q6. Are there clear differences between borrowers in the USA, UK, and Canada?
   Answer: no. Canada 21.9%, UK 21.7%, USA 21.9%, same average rate (11.0%) and similar volume. */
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

/* ---------- Q7. Which loan grades or terms seem safer, and which are riskier?
   (a) Grade. Answer: A to C are safer (10.0% to 20.7%). The cliff is C to D (59.0%); G is 98.4%. */
SELECT
    p.loan_grade,
    COUNT(*)                                        AS loans,
    CAST(AVG(CAST(f.is_default AS FLOAT)) * 100 AS DECIMAL(5,1)) AS default_rate_pct,
    CAST(AVG(f.loan_int_rate) AS DECIMAL(5,2))      AS avg_interest_rate_pct
FROM p01.fact_loan AS f
JOIN p01.dim_loan_product AS p ON p.loan_product_key = f.loan_product_key
GROUP BY p.loan_grade
ORDER BY p.loan_grade;

/* ---------- Q7 (b) Term. Answer: terms barely differ, 12 months 19.9% vs 60 months 22.3%. */
SELECT
    p.loan_term_label,
    COUNT(*)                                        AS loans,
    CAST(AVG(CAST(f.is_default AS FLOAT)) * 100 AS DECIMAL(5,1)) AS default_rate_pct
FROM p01.fact_loan AS f
JOIN p01.dim_loan_product AS p ON p.loan_product_key = f.loan_product_key
GROUP BY p.loan_term_label, p.loan_term_months
ORDER BY p.loan_term_months;

/* ---------- Brief goal: explore how loan size, income and interest rates affect risk
   (a) Loan size. Answer: 18.0% for 5K-10K, rising to 28.2% at 15K-20K and 33.7% at 20K+. */
SELECT
    f.loan_amount_band,
    COUNT(*)                                        AS loans,
    CAST(AVG(CAST(f.is_default AS FLOAT)) * 100 AS DECIMAL(5,1)) AS default_rate_pct
FROM p01.fact_loan AS f
GROUP BY f.loan_amount_band
ORDER BY MIN(f.loan_amount_band_sort);

/* ---------- Brief goal (b) Income. Answer: 54.4% under 25K, falling to 8.7% at 150K+. */
SELECT
    b.income_band,
    COUNT(*)                                        AS loans,
    CAST(AVG(CAST(f.is_default AS FLOAT)) * 100 AS DECIMAL(5,1)) AS default_rate_pct
FROM p01.fact_loan AS f
JOIN p01.dim_borrower AS b ON b.borrower_key = f.borrower_key
GROUP BY b.income_band
ORDER BY MIN(b.income_band_sort);

/* ---------- Brief goal (c) Interest rate. Answer: 9.4% under 8%, 49.3% at 14-17%, 67.7% at 17%+.
   3,116 loans have no rate in the source (20.7% default). */
SELECT
    f.int_rate_band,
    COUNT(*)                                        AS loans,
    CAST(AVG(CAST(f.is_default AS FLOAT)) * 100 AS DECIMAL(5,1)) AS default_rate_pct
FROM p01.fact_loan AS f
GROUP BY f.int_rate_band
ORDER BY MIN(f.int_rate_band_sort);

/* ---------- Q8. Can groups of borrowers be identified that look "safe" versus "risky"?
   (deciles of the logistic regression probability of default, python/credit_scoring.py)
   Answer: yes. The safest 10% default at 1.4%, the riskiest 10% at 83.8%; predicted and actual match. */
SELECT
    m.risk_decile,
    COUNT(*)                                        AS loans,
    CAST(AVG(m.pd_score) * 100 AS DECIMAL(5,1))     AS avg_predicted_pd_pct,
    CAST(AVG(CAST(f.is_default AS FLOAT)) * 100 AS DECIMAL(5,1)) AS actual_default_rate_pct
FROM p01.fact_loan AS f
JOIN p01.model_scores AS m ON m.client_id = f.loan_id
GROUP BY m.risk_decile
ORDER BY m.risk_decile;

/* ---------- Brief goal: suggest ways to adjust lending policy to be safer and fairer
   Rule tested: approve only loans with predicted PD at or below 50% (same rule as the Power BI what-if).
   Answer: approves 84.6%, avoids 3,729 defaults (52.5%), approved book defaults at 12.3% instead of 21.8%.
   Cost: 1,274 good loans declined and $59.0M less lent out of $312.4M. */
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
