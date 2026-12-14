# SQL query guide

Every SQL script in this project, in the order it runs. Each section says why the script exists and what each block does. It also shows the full query and the result it gave on the real data (SQL Server 2022, database `PortfolioDB`, schema `p01`). The SQL files are in [`sql/`](../sql).

## Run order

| Step | File | Type | What it does | Output |
|---|---|---|---|---|
| 0 | `sql/00_setup.sql` | DDL | Creates the database, schema `p01`, and the load log | `PortfolioDB`, `p01`, `meta.load_log` |
| 1 | `python/load_to_sql.py` | Python | Loads every sheet of the Excel file as text | `p01.raw_..._credit_risk_data` (32,581 rows), `p01.raw_..._data_dictionary` (29 rows) |
| 1b | `sql/00b_profiling.sql` | Profiling | Counts rows, duplicates, blanks, impossible values and each data issue | The numbers in [data_audit.md](data_audit.md) |
| 2 | `sql/01_staging.sql` | View | Types, cleans, flags and bands every loan | `p01.stg_loans` |
| 3 | `sql/02_star_schema.sql` | Views | Builds the star schema | `p01.fact_loan`, `dim_borrower`, `dim_geography`, `dim_loan_product` |
| 4 | `sql/03_validation.sql` | Checks | Reconciles raw, staging and fact; checks keys and casts | PASS / FAIL table |
| 5 | `python/credit_scoring.py` | Python | Trains the PD model and writes one score per loan | `p01.model_scores` |
| 6 | `sql/04_business_questions.sql` | Analysis | Answers each brief question in SQL (cross-check of the DAX) | One result set per question |

![SQL schema](images/sql_schema.png)

```mermaid
erDiagram
    dim_borrower     ||--o{ fact_loan : "borrower_key"
    dim_geography    ||--o{ fact_loan : "geography_key"
    dim_loan_product ||--o{ fact_loan : "loan_product_key"
    fact_loan        ||--|| model_scores : "loan_id = client_id"
    fact_loan {
        int borrower_key FK
        int geography_key FK
        int loan_product_key FK
        string loan_id
        decimal loan_amount
        decimal loan_int_rate
        decimal loan_to_income_ratio
        decimal debt_to_income_ratio
        int is_default
        decimal defaulted_amount
    }
    dim_borrower {
        int borrower_key PK
        string client_id
        string age_band
        string home_ownership
        string employment_type
        string income_band
        string prior_default_on_file
        string credit_history_band
    }
    dim_geography {
        int geography_key PK
        string country
        string state
        string city
    }
    dim_loan_product {
        int loan_product_key PK
        string loan_intent
        string loan_grade
        string grade_tier
        int loan_term_months
    }
    model_scores {
        string client_id PK
        decimal pd_score
        int risk_decile
        string model_set
    }
```

---

## 0. Setup: `sql/00_setup.sql`

**Why:** one database for the whole portfolio, with one schema per project. This keeps every table for this project under `p01`.

**Blocks**
- `CREATE DATABASE PortfolioDB` only runs if the database does not exist, so the script is safe to re-run.
- It creates schema `p01` for the project's tables and views, and schema `meta` for housekeeping.
- `meta.load_log` gets one row per loaded table (file, rows, columns, time), so every load can be audited.

<details><summary>Full query: 00_setup.sql</summary>

```sql
/* ============================================================
   PortfolioDB setup for the Credit Risk project
   Run once in SSMS, connected to localhost.
   Safe to re-run.
   ============================================================ */

IF DB_ID('PortfolioDB') IS NULL
    CREATE DATABASE PortfolioDB;
GO

USE PortfolioDB;
GO

IF SCHEMA_ID('p01') IS NULL EXEC('CREATE SCHEMA p01');
IF SCHEMA_ID('meta') IS NULL EXEC('CREATE SCHEMA meta');
GO

IF OBJECT_ID('meta.load_log') IS NULL
CREATE TABLE meta.load_log (
    load_id       INT IDENTITY(1,1) PRIMARY KEY,
    project_code  CHAR(3)        NOT NULL,
    table_name    NVARCHAR(256)  NOT NULL,
    source_file   NVARCHAR(400)  NOT NULL,
    row_count     INT            NOT NULL,
    column_count  INT            NOT NULL,
    loaded_at     DATETIME2(0)   NOT NULL DEFAULT SYSDATETIME()
);
GO

/* Quick check */
SELECT name FROM sys.schemas WHERE name IN ('p01', 'meta');
```

</details>

**Result:** schemas `p01` and `meta` exist, and `meta.load_log` is empty and ready.

---

## 1. Load: `python/load_to_sql.py`

**Why:** the loader keeps the raw data exactly as delivered, so every later step can be traced back to the source.

**What it does**
1. It unzips anything in `data/raw/`.
2. It reads every sheet of every Excel file **as text**, so values like ` 9.5` or blanks are not silently changed.
3. It renames the columns to snake_case and adds `_source_file` and `_loaded_at`.
4. It writes `p01.raw_<file>_<sheet>`, counts the rows back in SQL, and logs them in `meta.load_log`.

**Result**

| Table | Rows | Columns |
|---|---|---|
| `p01.raw_credit_risk_dataset_onyx_data_september_25_credit_risk_data` | 32,581 | 29 |
| `p01.raw_credit_risk_dataset_onyx_data_september_25_data_dictionary` | 29 | 2 |

---

## 1b. Profiling: `sql/00b_profiling.sql`

**Why:** before cleaning anything, every problem is counted, so each cleaning rule is backed by a number.

**What it does:** seven read-only queries on the raw table: row count and unique clients, duplicates ignoring the ID, blanks per column, minimum and maximum, a count of each issue in one CTE query, category values, and the geography check. Each query has its result written in a comment above it.

**Result:** 32,581 unique clients, 0 duplicates, 895 blank employment lengths, 3,116 blank interest rates, ages up to 144, 338 rows where `loan_percent_income` disagrees with amount / income, and 1,421 unemployed borrowers with an employment length. The full list and the rule for each issue are in [data_audit.md](data_audit.md).

---

## 2. Staging: `sql/01_staging.sql`

**Why:** the raw table is all text and has data quality issues. Staging is the one place where types, labels and cleaning rules are applied, and every rule can be seen in SQL. The rules come from the audit in [data_audit.md](data_audit.md).

**Blocks**
- **CTE `typed`.** `TRY_CAST(NULLIF(LTRIM(RTRIM(col)), '') AS type)` trims each value, turns blanks into NULL and casts the type without failing the whole query. Category codes are upper-cased so the mapping below is reliable. `cb_person_default_on_file` Y/N becomes 1/0.
- **CTE `flagged`.** It adds 7 data-quality flags (1 = issue):
  - age over 100;
  - impossible employment length;
  - missing employment length;
  - income over 1M;
  - missing interest rate;
  - "Unemployed" with tenure;
  - `loan_percent_income` that does not match amount / income.
- **CTE `cleaned`.** It applies the two fixing rules. An invalid age or employment length is set to NULL, and the raw value is kept in `*_raw`.
- **Final SELECT:**
  - title-case labels (RENT to Rent, DEBTCONSOLIDATION to Debt Consolidation);
  - BC renamed to British Columbia;
  - reporting bands for age, income, loan amount, interest rate, loan-to-income, debt-to-income and credit history, each with a `*_sort` column so Power BI sorts them correctly;
  - `dq_flag_count` and `dq_flag`.

<details><summary>Full query: 01_staging.sql</summary>

```sql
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
```

</details>

**Result** (quick check at the end of the script)

| stg_rows | rows_with_any_flag |
|---|---|
| 32,581 | 5,538 |

---

## 3. Star schema: `sql/02_star_schema.sql`

**Why:** Power BI works best with a star: one fact table of loans and small dimension tables to slice by. All four objects are views on `stg_loans`, so a fix in staging flows straight through.

**Blocks**
- **`dim_geography`.** It takes the distinct country, state and city (with coordinates), and `DENSE_RANK()` builds a stable surrogate key.
- **`dim_loan_product`.** It takes the distinct intent, grade and term combinations that exist (166). It adds `loan_grade_sort` (A=1 to G=7), a `grade_tier` (Prime, Near prime, Subprime, Deep subprime) and a term label.
- **`dim_borrower`.** One row per client, with demographics, employment, income band, prior default (Yes/No) and credit history band. The key comes from `ROW_NUMBER()`.
- **`fact_loan`.** One row per loan. It joins back to each dimension on its natural attributes to pick up the surrogate keys, so every fact key is guaranteed to exist. Measures: amount, rate, income, ratios, `is_default`, and `defaulted_amount` (the loan amount if it defaulted). It also carries the loan-level bands and the data-quality flags.
- There is **no date dimension**, because the source has no dates.

<details><summary>Full query: 02_star_schema.sql</summary>

```sql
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
```

</details>

**Result**

| view_name | rows |
|---|---|
| fact_loan | 32,581 |
| dim_borrower | 32,581 |
| dim_geography | 18 |
| dim_loan_product | 166 |

---

## 4. Validation: `sql/03_validation.sql`

**Why:** to prove that nothing was lost or changed between the source and the report. Every check prints PASS or FAIL.

**Blocks**
1. **Reconciliation:** row count, default rate and total loan amount must be equal in raw, staging and fact.
2. **Keys:** no fact row without a dimension row (orphans), and no duplicate keys in any dimension or in the fact.
3. **Cast failures:** a raw value was present but the typed value is NULL. This must be 0 apart from the rule-based NULLs.
4. **Unmapped labels:** any label left in raw upper case would fail here.
5. **Flag counts:** the numbers used in the data audit.

<details><summary>Full query: 03_validation.sql</summary>

```sql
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
```

</details>

**Results**

| check_name | raw_value | stg_value | fact_value | result |
|---|---|---|---|---|
| row count | 32,581 | 32,581 | 32,581 | PASS |
| default rate % | 21.82 |  | 21.82 | PASS |
| total loan amount | 312,431,300 | 312,431,300 | 312,431,300 | PASS |

| check_name | bad_rows | result |
|---|---|---|
| orphan borrower_key | 0 | PASS |
| orphan geography_key | 0 | PASS |
| orphan loan_product_key | 0 | PASS |
| duplicate borrower_key | 0 | PASS |
| duplicate geography_key | 0 | PASS |
| duplicate loan_product_key | 0 | PASS |
| duplicate loan_id in fact | 0 | PASS |

| check_name | bad_values |
|---|---|
| cast failures (all typed columns) | 0 |

| check_name | bad_rows | result |
|---|---|---|
| unmapped labels | 0 | PASS |

| flag_age_invalid | flag_emp_length_invalid | flag_emp_length_missing | flag_income_outlier | flag_int_rate_missing | flag_unemployed_with_tenure | flag_lpi_rounding_mismatch | rows_with_any_flag | clean_rows |
|---|---|---|---|---|---|---|---|---|
| 5 | 2 | 895 | 9 | 3,116 | 1,421 | 338 | 5,538 | 27,043 |

Every check passes. The same totals are re-checked in Python against the Excel file (`python/validate_totals.py`) and in Power BI (see the Validate stage in [HOW_IT_WAS_BUILT.md](HOW_IT_WAS_BUILT.md)).

---

## 5. Model scores: `python/credit_scoring.py`

**Why:** the brief asks which borrowers look safe and which look risky. A probability of default (PD) for every loan makes that measurable and drives the approval what-if in Power BI.

The script reads `fact_loan` joined to the dimensions and trains a logistic regression (70/30 stratified split, test AUC 0.874). It then writes this table:

```sql
CREATE TABLE p01.model_scores (
    client_id    VARCHAR(50)  NOT NULL PRIMARY KEY,
    pd_score     DECIMAL(9,6) NOT NULL,   -- probability of default, 0 to 1
    risk_decile  TINYINT      NOT NULL,   -- 1 = safest 10%, 10 = riskiest 10%
    model_set    VARCHAR(10)  NOT NULL    -- train or test
);
```

The method and the drivers are described in [model_results.md](model_results.md).

---

## 6. Business questions: `sql/04_business_questions.sql`

**Why:** to answer the brief's questions, and only those, directly in SQL, in the brief's order. Each query has its answer in a comment. Each number here matches the Power BI report, so this file is also an independent check of the DAX measures.

**Pattern used in every query:** `AVG(CAST(is_default AS FLOAT)) * 100` gives the default rate, because `is_default` is 1 or 0. Joins always run from `fact_loan` to a dimension on its surrogate key.

### Baseline: the whole book (every answer is compared with this rate)

```sql
SELECT
    COUNT(*)                                        AS loans,
    SUM(f.is_default)                               AS defaults,
    CAST(AVG(CAST(f.is_default AS FLOAT)) * 100 AS DECIMAL(5,2)) AS default_rate_pct,
    SUM(f.loan_amount)                              AS total_lent_usd,
    SUM(f.defaulted_amount)                         AS defaulted_amount_usd,
    CAST(SUM(f.defaulted_amount) * 100.0 / SUM(f.loan_amount) AS DECIMAL(5,2)) AS defaulted_share_pct
FROM p01.fact_loan AS f;
```

**Result**

| loans | defaults | default_rate_pct | total_lent_usd | defaulted_amount_usd | defaulted_share_pct |
|---|---|---|---|---|---|
| 32,581 | 7,108 | 21.82 | 312,431,300 | 77,125,375 | 24.69 |

**Answer:** The book: 32,581 loans, 7,108 defaults (21.82%), $312.4M lent, $77.1M of it on loans that defaulted (24.7%).

### Q1. Which types of borrowers are more likely to default? (top 10 groups, min 300 loans)

```sql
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
```

**Result**

| loan_grade | home_ownership | lti_band | loans | default_rate_pct |
|---|---|---|---|---|
| C | Rent | 30-40% | 344 | 92.2 |
| B | Rent | 30-40% | 618 | 90.0 |
| A | Rent | 30-40% | 362 | 89.2 |
| D | Rent | 20-30% | 534 | 70.2 |
| D | Rent | 10-20% | 759 | 67.3 |
| D | Rent | Under 10% | 417 | 65.9 |
| D | Mortgage | 10-20% | 462 | 43.9 |
| D | Mortgage | Under 10% | 303 | 38.9 |
| C | Rent | 20-30% | 850 | 19.5 |
| B | Rent | 20-30% | 1,241 | 15.4 |

**Answer:** The riskiest profile is a renter borrowing 30 to 40% of income: about 90% default even in grades A to C. Grade D renters follow at 66 to 70%.

### Q2. Do certain loan purposes (education, medical, personal, debt consolidation) carry more risk?

```sql
SELECT
    p.loan_intent,
    COUNT(*)                                        AS loans,
    CAST(AVG(CAST(f.is_default AS FLOAT)) * 100 AS DECIMAL(5,1)) AS default_rate_pct
FROM p01.fact_loan AS f
JOIN p01.dim_loan_product AS p ON p.loan_product_key = f.loan_product_key
GROUP BY p.loan_intent
ORDER BY default_rate_pct DESC;
```

**Result**

| loan_intent | loans | default_rate_pct |
|---|---|---|
| Debt Consolidation | 5,212 | 28.6 |
| Medical | 6,071 | 26.7 |
| Home Improvement | 3,605 | 26.1 |
| Personal | 5,521 | 19.9 |
| Education | 6,453 | 17.2 |
| Venture | 5,719 | 14.8 |

**Answer:** Debt consolidation (28.6%), medical (26.7%) and home improvement (26.1%) are above the 21.8% average. Venture (14.8%) and education (17.2%) are the safest.

### Q3. How do loan-to-income and debt-to-income ratios relate to repayment? (a) Loan-to-income

```sql
SELECT
    f.lti_band,
    COUNT(*)                                        AS loans,
    CAST(AVG(CAST(f.is_default AS FLOAT)) * 100 AS DECIMAL(5,1)) AS default_rate_pct
FROM p01.fact_loan AS f
GROUP BY f.lti_band
ORDER BY MIN(f.loan_to_income_ratio);
```

**Result**

| lti_band | loans | default_rate_pct |
|---|---|---|
| Under 10% | 9,475 | 11.5 |
| 10-20% | 12,221 | 14.6 |
| 20-30% | 6,728 | 21.3 |
| 30-40% | 2,852 | 64.0 |
| 40%+ | 1,305 | 74.6 |

**Answer:** Default climbs steeply with loan-to-income: 11.5% under 10% of income, then a jump at 30% (64.0%), reaching 74.6% at 40%+.

### Q3 (b) Debt-to-income (debt fields are simulated in the source)

```sql
SELECT
    f.dti_band,
    COUNT(*)                                        AS loans,
    CAST(AVG(CAST(f.is_default AS FLOAT)) * 100 AS DECIMAL(5,1)) AS default_rate_pct
FROM p01.fact_loan AS f
GROUP BY f.dti_band
ORDER BY MIN(f.debt_to_income_ratio);
```

**Result**

| dti_band | loans | default_rate_pct |
|---|---|---|
| Under 20% | 4,109 | 11.1 |
| 20-40% | 18,487 | 15.0 |
| 40-60% | 8,675 | 33.9 |
| 60-80% | 1,236 | 71.8 |
| 80%+ | 74 | 74.3 |

**Answer:** Debt-to-income shows the same shape: 11.1% under 20%, 33.9% at 40 to 60%, 71.8% at 60 to 80%. The debt fields are simulated in the source, so treat this as indicative.

### Q4. Does employment type or home ownership make a difference? (a) Home ownership

```sql
SELECT
    b.home_ownership,
    COUNT(*)                                        AS loans,
    CAST(AVG(CAST(f.is_default AS FLOAT)) * 100 AS DECIMAL(5,1)) AS default_rate_pct
FROM p01.fact_loan AS f
JOIN p01.dim_borrower AS b ON b.borrower_key = f.borrower_key
GROUP BY b.home_ownership
ORDER BY default_rate_pct DESC;
```

**Result**

| home_ownership | loans | default_rate_pct |
|---|---|---|
| Rent | 16,446 | 31.6 |
| Other | 107 | 30.8 |
| Mortgage | 13,444 | 12.6 |
| Own | 2,584 | 7.5 |

**Answer:** Renters (31.6%) default about 4 times as often as owners (7.5%), and 2.5 times as often as mortgage holders (12.6%).

### Q4 (b) Employment type

```sql
SELECT
    b.employment_type,
    COUNT(*)                                        AS loans,
    CAST(AVG(CAST(f.is_default AS FLOAT)) * 100 AS DECIMAL(5,1)) AS default_rate_pct
FROM p01.fact_loan AS f
JOIN p01.dim_borrower AS b ON b.borrower_key = f.borrower_key
GROUP BY b.employment_type
ORDER BY default_rate_pct DESC;
```

**Result**

| employment_type | loans | default_rate_pct |
|---|---|---|
| Unemployed | 1,672 | 22.7 |
| Self-employed | 4,926 | 22.5 |
| Part-time | 6,510 | 21.8 |
| Full-time | 19,473 | 21.6 |

**Answer:** Employment type barely matters: 21.6% (full-time) to 22.7% (unemployed).

### Q5. How do past defaults or longer credit histories affect loan outcomes? (a) Past default on file

```sql
SELECT
    b.prior_default_on_file,
    COUNT(*)                                        AS loans,
    CAST(AVG(CAST(f.is_default AS FLOAT)) * 100 AS DECIMAL(5,1)) AS default_rate_pct
FROM p01.fact_loan AS f
JOIN p01.dim_borrower AS b ON b.borrower_key = f.borrower_key
GROUP BY b.prior_default_on_file
ORDER BY default_rate_pct DESC;
```

**Result**

| prior_default_on_file | loans | default_rate_pct |
|---|---|---|
| Yes | 5,745 | 37.8 |
| No | 26,836 | 18.4 |

**Answer:** A default on file doubles the risk: 37.8% vs 18.4%.

### Q5 (b) Credit history length

```sql
SELECT
    b.credit_history_band,
    COUNT(*)                                        AS loans,
    CAST(AVG(CAST(f.is_default AS FLOAT)) * 100 AS DECIMAL(5,1)) AS default_rate_pct
FROM p01.fact_loan AS f
JOIN p01.dim_borrower AS b ON b.borrower_key = f.borrower_key
GROUP BY b.credit_history_band
ORDER BY MIN(b.credit_history_years);
```

**Result**

| credit_history_band | loans | default_rate_pct |
|---|---|---|
| 2-4 yrs | 17,833 | 22.7 |
| 5-9 yrs | 9,436 | 20.7 |
| 10-14 yrs | 3,733 | 20.3 |
| 15+ yrs | 1,579 | 21.7 |

**Answer:** Credit history length barely matters: 20.3% to 22.7% across all bands.

### Q6. Are there clear differences between borrowers in the USA, UK, and Canada?

```sql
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
```

**Result**

| country | loans | total_lent_usd | default_rate_pct | avg_interest_rate_pct |
|---|---|---|---|---|
| Canada | 10,785 | 103,986,650 | 21.9 | 11.04 |
| UK | 10,944 | 104,778,350 | 21.7 | 11.00 |
| USA | 10,852 | 103,666,300 | 21.9 | 11.00 |

**Answer:** No real country difference: Canada 21.9%, UK 21.7%, USA 21.9%, with the same average rate (11.0%) and similar volume.

### Q7. Which loan grades or terms seem safer, and which are riskier? (a) Grade

```sql
SELECT
    p.loan_grade,
    COUNT(*)                                        AS loans,
    CAST(AVG(CAST(f.is_default AS FLOAT)) * 100 AS DECIMAL(5,1)) AS default_rate_pct,
    CAST(AVG(f.loan_int_rate) AS DECIMAL(5,2))      AS avg_interest_rate_pct
FROM p01.fact_loan AS f
JOIN p01.dim_loan_product AS p ON p.loan_product_key = f.loan_product_key
GROUP BY p.loan_grade
ORDER BY p.loan_grade;
```

**Result**

| loan_grade | loans | default_rate_pct | avg_interest_rate_pct |
|---|---|---|---|
| A | 10,777 | 10.0 | 7.33 |
| B | 10,451 | 16.3 | 11.00 |
| C | 6,458 | 20.7 | 13.46 |
| D | 3,626 | 59.0 | 15.36 |
| E | 964 | 64.4 | 17.01 |
| F | 241 | 70.5 | 18.61 |
| G | 64 | 98.4 | 20.25 |

**Answer:** Grades A to C are safe (10.0% to 20.7%). The cliff is C to D (59.0%), and G is 98.4%. The interest rate rises with grade, but not enough to price in that risk.

### Q7 (b) Term

```sql
SELECT
    p.loan_term_label,
    COUNT(*)                                        AS loans,
    CAST(AVG(CAST(f.is_default AS FLOAT)) * 100 AS DECIMAL(5,1)) AS default_rate_pct
FROM p01.fact_loan AS f
JOIN p01.dim_loan_product AS p ON p.loan_product_key = f.loan_product_key
GROUP BY p.loan_term_label, p.loan_term_months
ORDER BY p.loan_term_months;
```

**Result**

| loan_term_label | loans | default_rate_pct |
|---|---|---|
| 12 months | 3,340 | 19.9 |
| 24 months | 6,374 | 22.1 |
| 36 months | 12,944 | 21.8 |
| 60 months | 9,923 | 22.3 |

**Answer:** Terms differ only a little: 12 months 19.9%, 60 months 22.3%.

### Brief goal: how loan size, income and interest rates affect risk

```sql
-- (a) Loan size
SELECT f.loan_amount_band, COUNT(*) AS loans,
       CAST(AVG(CAST(f.is_default AS FLOAT)) * 100 AS DECIMAL(5,1)) AS default_rate_pct
FROM p01.fact_loan AS f
GROUP BY f.loan_amount_band
ORDER BY MIN(f.loan_amount_band_sort);

-- (b) Income (same shape with JOIN p01.dim_borrower and b.income_band)
-- (c) Interest rate (same shape with f.int_rate_band)
```

**Result**

| Loan size | Loans | Default % | | Income | Loans | Default % | | Interest rate | Loans | Default % |
|---|---|---|---|---|---|---|---|---|---|---|
| Under 5K | 7,446 | 20.8 | | Under 25K | 2,243 | 54.4 | | Under 8% | 7,770 | 9.4 |
| 5K-10K | 11,419 | 18.0 | | 25K-50K | 11,061 | 29.1 | | 8-11% | 7,150 | 15.1 |
| 10K-15K | 7,285 | 20.9 | | 50K-75K | 9,821 | 17.6 | | 11-14% | 8,978 | 19.6 |
| 15K-20K | 3,275 | 28.2 | | 75K-100K | 4,886 | 10.9 | | 14-17% | 4,724 | 49.3 |
| 20K+ | 3,156 | 33.7 | | 100K-150K | 3,273 | 9.0 | | 17%+ | 843 | 67.7 |
| | | | | 150K+ | 1,297 | 8.7 | | Missing | 3,116 | 20.7 |

**Answer:** Interest rate is a strong signal (9.4% under 8% to 67.7% at 17%+), and so is income (54.4% under $25K to 8.7% at $150K+). Loan size matters less: 18.0% at $5K to $10K, 33.7% at $20K+.

### Q8. Can groups of borrowers be identified that look "safe" versus "risky"? (model risk deciles)

```sql
SELECT
    m.risk_decile,
    COUNT(*)                                        AS loans,
    CAST(AVG(m.pd_score) * 100 AS DECIMAL(5,1))     AS avg_predicted_pd_pct,
    CAST(AVG(CAST(f.is_default AS FLOAT)) * 100 AS DECIMAL(5,1)) AS actual_default_rate_pct
FROM p01.fact_loan AS f
JOIN p01.model_scores AS m ON m.client_id = f.loan_id
GROUP BY m.risk_decile
ORDER BY m.risk_decile;
```

**Result**

| risk_decile | loans | avg_predicted_pd_pct | actual_default_rate_pct |
|---|---|---|---|
| 1 | 3,259 | 0.8 | 1.4 |
| 2 | 3,258 | 1.9 | 2.6 |
| 3 | 3,258 | 3.5 | 4.9 |
| 4 | 3,258 | 5.6 | 6.5 |
| 5 | 3,258 | 8.7 | 8.5 |
| 6 | 3,258 | 13.3 | 10.5 |
| 7 | 3,258 | 20.6 | 18.6 |
| 8 | 3,258 | 32.7 | 29.0 |
| 9 | 3,258 | 51.2 | 52.4 |
| 10 | 3,258 | 80.4 | 83.8 |

**Answer:** The model separates risk well: the safest decile defaults at 1.4% and the riskiest at 83.8%. Predicted and actual rates line up in every decile.

### Brief goal: safer and fairer lending policy (approve only loans with predicted PD at or below 50%, same rule as the DAX)

```sql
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
```

**Result**

| cutoff_pct | approval_rate_pct | defaults_avoided | share_of_defaults_avoided_pct | approved_default_rate_pct | good_loans_declined | approved_volume_usd | volume_lost_usd |
|---|---|---|---|---|---|---|---|
| 50.0 | 84.6 | 3,729 | 52.5 | 12.3 | 1,274 | 253,453,950 | 58,977,350 |

**Answer:** At a 50% PD cut-off: 84.6% of loans are approved and 3,729 defaults (52.5%) are avoided. The approved book defaults at 12.3% instead of 21.8%. The cost is 1,274 good loans declined and $59.0M less lent, out of $312.4M.

