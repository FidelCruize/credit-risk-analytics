# p01 Credit Risk: Learning Guide

This guide explains everything that was done for the Credit Risk project, step by step, so you can do it again on your own for the next projects. Every piece of code here is the REAL code from the project files, not an invented example.

**How to read this guide:** each section first explains WHY we do something, then HOW. Read the WHY parts carefully. In an interview you will be asked why you made a choice far more often than how you typed it.

**Your tools:**
- Windows
- VS Code (with its terminal)
- SSMS 20 or 22 (SQL Server Management Studio)
- SQL Server running on your own PC (called `localhost`)
- Python inside a `.venv`

---

## Contents

1. The big picture
2. Download and folder setup
3. Python venv and loading the data
4. SSMS basics
5. Profiling: finding the problems in the data
6. The staging view (01_staging.sql)
7. The star schema (02_star_schema.sql)
8. Validation (03_validation.sql and validate_totals.py)
9. Practice exercises
10. Glossary

---

## 1. The big picture

### WHY layers?

Raw data is never ready for a dashboard. It has wrong types (numbers stored as text), messy labels (RENT, DEBTCONSOLIDATION), impossible values (age 144) and blanks. If you clean it inside Power BI, nobody can see or check your rules, and you repeat the work in every report.

So we move the data through layers. Each layer has one job, and you can check each one before moving to the next.

```
 Onyx zip (Excel file)
        |
        |  scripts\load_to_sql.py p01   (Python)
        v
 RAW LAYER        p01.raw_...credit_risk_data         exact copy, every column is text
        |
        |  sql\01_staging.sql
        v
 STAGING LAYER    p01.stg_loans                        typed, cleaned, flagged, banded
        |
        |  sql\02_star_schema.sql
        v
 STAR SCHEMA      p01.fact_loan                        one row per loan (numbers)
                  p01.dim_borrower                     who borrowed
                  p01.dim_geography                    where
                  p01.dim_loan_product                 what kind of loan
        |
        |  sql\03_validation.sql  +  python\validate_totals.py
        v
 VALIDATION       every total must match the original file
        |
        v
 POWER BI         connects to the star schema views only
```

### Why each layer exists

| Layer | Why it exists |
|---|---|
| Raw | A faithful copy of the source. If anything looks wrong later, you can always compare against raw. We never edit it. Everything is loaded as text so that nothing is lost or silently changed during the load. |
| Staging | The ONE place where cleaning rules live. Anyone can open `01_staging.sql` and read exactly what you changed and why. |
| Star schema | The shape Power BI works best with: one central table of numbers (fact) surrounded by tables of descriptions (dimensions). |
| Validation | Proof that the cleaning did not lose or double count anything. Seniors are trusted because they prove their numbers. |

**Views, not tables:** staging and the star schema are VIEWS. A view is a saved query: it stores no data of its own and always reads fresh from the layer below. If you reload raw, every view updates automatically.

---

## 2. Download and folder setup

### Where the data came from

- **Challenge page:** `https://datadna.onyxdata.co.uk/challenges/september-2025-datadna-credit-risk-analytics-challenge/`
- **Download Dataset button:** points to `https://datadna.onyxdata.co.uk/wp-content/uploads/2025/09/DataDNA-Dataset-Challenge-Credit-Risk-Analytics-Dataset-September-2025.zip` (8.0 MB). The challenge has ended, so no login was needed.

### The folders

```
data-analytics-portfolio\                         (the repo)
  projects\
    01-banking-fintech\
      p01-credit-risk\
        data\raw\                                 the zip, and the folder it extracts into
        docs\source\                              brief, READ ME, PDFs from the zip
        docs\data_audit.md                        the audit
        docs\LEARNING_GUIDE.md                    this guide
        sql\01_staging.sql
        sql\02_star_schema.sql
        sql\03_validation.sql
        python\validate_totals.py
```

**WHY this structure:**
- **One folder per project:** every project looks the same, so a recruiter who opens one knows where to find everything in all the others.
- **`data\raw`:** holds only what the provider gave you, untouched.

### Why the non-data files were moved to docs\source

The zip contained 5 files:

| File | What it is |
|---|---|
| Credit_Risk_Dataset_Onyx_Data_September_25.xlsx | THE DATA |
| Credit Risk Analytics Challenge Brief.docx | the business questions |
| READ ME BEFORE PARTICIPATING.txt | how to enter the challenge |
| Cheat_Sheet_ZoomCharts.pdf | ZoomCharts help |
| ZoomCharts_Mini_Challenge.pdf | ZoomCharts help |

The loader script reads EVERY `.csv` and `.txt` file it finds in `data\raw` as a table. Here is the line in `scripts\load_to_sql.py` that does it:

```python
        if ext in (".csv", ".txt"):
            frames.append((f"raw_{snake(f.stem)}", f, read_csv(f)))
```

The READ ME is a `.txt` file, but it is a letter, not a table. So the first run crashed with:

```
pandas.errors.ParserError: Expected 14 fields in line 5, saw 31
```

That means pandas tried to split the READ ME into columns: line 1 seemed to have 14 "columns", but line 5 had 31, which is impossible in a table. Nothing had been written to SQL yet, because the crash happened while reading files, before any loading.

**The fix:** move the 4 non-data files to `docs\source\`, so `data\raw` holds only data. Then the load ran cleanly.

**Lesson for every future project:** after unzipping, look at what is inside. Keep only real data files (csv, xlsx) in `data\raw`, and put briefs, readmes and PDFs in `docs\source`.

---

## 3. Python venv and loading the data

### What a venv is (WHY)

Python packages (pandas, sqlalchemy and so on) have versions. Different projects can need different versions. A **virtual environment** (venv) is a private folder of packages for ONE project, so installing something for this portfolio never breaks anything else on your PC, and the other way round.

Our venv is the `.venv` folder in the repo. It already contains pandas, openpyxl, sqlalchemy and pyodbc. It is NOT uploaded to GitHub (it is big and anyone can rebuild it from `scripts\requirements.txt`).

### Opening the terminal in VS Code

1. In VS Code: **File > Open Folder** and choose `C:\Users\USER\Documents\Data-Analytics-Portfolio\data-analytics-portfolio`.
2. Menu **Terminal > New Terminal**. A terminal opens at the bottom, already in the repo folder.

### Activating the venv

The VS Code terminal is PowerShell by default. Type:

```
.venv\Scripts\activate
```

If you use CMD instead, the command is `.venv\Scripts\activate.bat`.

**What `(.venv)` means:** after activating, the prompt starts with `(.venv)`, for example:

```
(.venv) PS C:\Users\USER\Documents\Data-Analytics-Portfolio\data-analytics-portfolio>
```

It means "the python command now uses the project's private packages". If you do not see `(.venv)`, the python you run will not find pandas.

**If PowerShell says running scripts is disabled:** skip activation and call the venv's python directly. It does exactly the same:

```
.venv\Scripts\python scripts\load_to_sql.py p01
```

### Running the loader

```
python scripts\load_to_sql.py p01
```

Output from our run:

```
Project p01: projects\01-banking-fintech\p01-credit-risk\data\raw
  p01.raw_credit_risk_dataset_onyx_data_september_25_credit_risk_data    32,581 rows   29 cols  OK
  p01.raw_credit_risk_dataset_onyx_data_september_25_data_dictionary        29 rows    2 cols  OK
Done.
```

**What each part means:**
- **`Project p01: ...`:** the folder it found.
- **One line per table created:** the Excel file had 2 sheets, so we got 2 tables. The table name is `raw_` + the file name + the sheet name, in lower case with underscores.
- **`32,581 rows  29 cols`:** what landed in SQL Server.
- **`OK`:** the script counted the rows in SQL afterwards, and they match the rows it read from the file. If they did not match, it would print `MISMATCH`.

The script also extracted the zip the first time it ran. That is why a folder with the zip's name now sits next to the zip in `data\raw`.

### What the loader does, in plain English

1. Finds `projects\*\p01-*\data\raw`.
2. Unzips any zip there.
3. Reads every csv, txt and Excel sheet as TEXT (`dtype=str`), so a value like `00123` or `16.020` is never changed.
4. Cleans the column names: `client_ID` becomes `client_id`, and spaces become `_`.
5. Adds two columns, `_source_file` and `_loaded_at`, so you always know where a row came from and when.
6. Writes each table into the `p01` schema, replacing it if it already exists.
7. Counts the rows in SQL and writes a line into `meta.load_log`.

### What meta.load_log is

It is a diary of every load. Look at it in SSMS with:

```sql
SELECT * FROM meta.load_log ORDER BY load_id;
```

| load_id | project_code | table_name | source_file | row_count | column_count | loaded_at |
|---|---|---|---|---|---|---|
| 1 | p01 | raw_..._credit_risk_data | Credit_Risk_Dataset_Onyx_Data_September_25.xlsx | 32581 | 29 | 2026-12-13 17:46:26 |
| 2 | p01 | raw_..._data_dictionary | Credit_Risk_Dataset_Onyx_Data_September_25.xlsx | 29 | 2 | 2026-12-13 17:46:26 |

**WHY it matters:** in an interview you can say "every load is logged with row counts, so I can prove the data in the warehouse matches the source file".

---

## 4. SSMS basics

### Connect

1. Open **SQL Server Management Studio**.
2. In the **Connect to Server** window, fill in:
   - **Server type:** Database Engine
   - **Server name:** `localhost`
   - **Authentication:** Windows Authentication (no password needed; it uses your Windows login)
   - **Trust server certificate:** tick it. In SSMS 20 it is a check box on the main window. Otherwise look under **Options > Connection Properties**, or set **Encryption** to Optional.
3. Click **Connect**.

**WHY tick Trust server certificate:** your local SQL Server uses a self-made security certificate. Without the tick, SSMS refuses to connect because it cannot verify that certificate. On your own PC this is safe.

### Find your objects

In **Object Explorer** (the panel on the left), expand **localhost > Databases > PortfolioDB**:
- **Tables:** the raw tables (`p01.raw_...`) and `meta.load_log` / `meta.project`.
- **Views:** `p01.stg_loans`, `p01.fact_loan`, `p01.dim_borrower`, `p01.dim_geography`, `p01.dim_loan_product`.

**Refresh:** if you create something and it does not appear, right-click the folder (Tables or Views) and choose **Refresh** (or press F5 while the folder is selected). Object Explorer does not update on its own.

**Quick look at data:** right-click a view and choose **Select Top 1000 Rows**.

### Run a query

1. Click **New Query** on the toolbar.
2. Choose the database in the drop-down on the toolbar (it often says `master`), and pick **PortfolioDB**. Or start your script with `USE PortfolioDB;` as all our scripts do.
3. Type a query, for example:
   ```sql
   SELECT TOP 10 * FROM p01.stg_loans;
   ```
4. Press **F5** (or click **Execute**). If you highlight part of the script first, only the highlighted part runs. This is very useful for running one query at a time.
5. Read the results:
   - The **Results** tab shows the rows.
   - The **Messages** tab shows errors and "(n rows affected)".
   - The bottom bar shows the row count and how long the query took.

### Open a .sql file

**File > Open > File** (Ctrl+O), then choose for example `projects\01-banking-fintech\p01-credit-risk\sql\01_staging.sql`. Then press F5 to run the whole file.

**Note on `GO`:** you will see `GO` between blocks in our scripts. `GO` is not SQL. It tells SSMS (and sqlcmd) "send everything above to the server as one batch". `CREATE VIEW` must be the first statement in its batch, which is why each view is surrounded by `GO`.

---

## 5. Profiling: finding the problems in the data

**WHY profile:** before cleaning anything, you must KNOW what is wrong, with counts. A senior never says "I cleaned the data". They say "5 ages over 100 were set to NULL and flagged". These are the queries that found every issue. Run them in SSMS against PortfolioDB.

**A note on the raw table:** every column in raw is TEXT. So to compare numbers, we convert with `TRY_CAST(... AS INT)`. A blank cell is stored as an empty string `''`, not as NULL. That is why we test `= ''`.

To save typing, remember the raw table name: `p01.raw_credit_risk_dataset_onyx_data_september_25_credit_risk_data`.

### 5.1 Row count and unique clients

```sql
SELECT COUNT(*) AS total_rows, COUNT(DISTINCT client_id) AS distinct_clients
FROM p01.raw_credit_risk_dataset_onyx_data_september_25_credit_risk_data;
```

- `COUNT(*)` counts every row.
- `COUNT(DISTINCT client_id)` counts the different IDs.
- If the two are equal, no client appears twice.

**Result:** 32,581 and 32,581. So the grain is one row per client, and each client has one loan.

### 5.2 Duplicate rows (ignoring the ID)

```sql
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
```

- **The inner query groups by every column except the ID**, so identical rows land in the same group.
- **`HAVING COUNT(*) > 1`** keeps only groups with more than one row, which are the duplicates.
- **The outer query counts those groups.**

**Result:** 0. WHY check without the ID: a common data problem is the same loan entered twice with two different IDs. A unique ID alone does not prove there are no duplicates.

### 5.3 Blanks (missing values)

```sql
SELECT
    SUM(CASE WHEN person_emp_length = '' THEN 1 ELSE 0 END) AS blank_emp_length,
    SUM(CASE WHEN loan_int_rate     = '' THEN 1 ELSE 0 END) AS blank_int_rate,
    SUM(CASE WHEN person_income     = '' THEN 1 ELSE 0 END) AS blank_income,
    SUM(CASE WHEN loan_amnt         = '' THEN 1 ELSE 0 END) AS blank_loan_amount,
    SUM(CASE WHEN loan_status       = '' THEN 1 ELSE 0 END) AS blank_loan_status
FROM p01.raw_credit_risk_dataset_onyx_data_september_25_credit_risk_data;
```

- `CASE WHEN ... THEN 1 ELSE 0 END` turns each row into 1 (blank) or 0 (filled).
- `SUM` adds them up, which gives the number of blanks in that column.

**Result:**
- employment length: 895 blanks (2.7%)
- interest rate: 3,116 blanks (9.6%)
- income, loan amount and loan status: 0 blanks

### 5.4 Minimum and maximum (finding impossible values)

```sql
SELECT
    MIN(TRY_CAST(person_age AS INT)) AS min_age,
    MAX(TRY_CAST(person_age AS INT)) AS max_age,
    MIN(TRY_CAST(person_income AS FLOAT)) AS min_income,
    MAX(TRY_CAST(person_income AS FLOAT)) AS max_income,
    MAX(TRY_CAST(NULLIF(person_emp_length, '') AS FLOAT)) AS max_emp_length
FROM p01.raw_credit_risk_dataset_onyx_data_september_25_credit_risk_data;
```

- `TRY_CAST(x AS INT)` converts text to a number. If it cannot, it returns NULL instead of crashing.
- `NULLIF(x, '')` turns a blank into NULL first.

**Result:**
- **Age:** 20 to **144**. Nobody is 144.
- **Income:** 4,000 to **6,000,000**.
- **Employment length:** up to **123** years.

These became rules R1, R2 and R4.

### 5.5 Counting each issue

This is the actual query that produced the issue counts in the audit:

```sql
WITH d AS (SELECT TRY_CAST(person_age AS int) age, TRY_CAST(NULLIF(person_emp_length,'') AS float) emp, TRY_CAST(person_income AS float) inc, TRY_CAST(loan_percent_income AS float) lpi, TRY_CAST(loan_to_income_ratio AS float) lti, TRY_CAST(loan_amnt AS float) amt, TRY_CAST(cb_person_cred_hist_length AS int) hist, employment_type, loan_status FROM p01.raw_credit_risk_dataset_onyx_data_september_25_credit_risk_data)
SELECT
 SUM(CASE WHEN age>100 THEN 1 ELSE 0 END) age_over_100,
 SUM(CASE WHEN emp>60 THEN 1 ELSE 0 END) emp_over_60,
 SUM(CASE WHEN emp>age-14 THEN 1 ELSE 0 END) emp_gt_age_minus_14,
 SUM(CASE WHEN hist>age-16 THEN 1 ELSE 0 END) credhist_gt_age_minus_16,
 SUM(CASE WHEN inc>1000000 THEN 1 ELSE 0 END) income_over_1m,
 SUM(CASE WHEN ABS(lpi-ROUND(amt/inc,2))>0.011 THEN 1 ELSE 0 END) lpi_mismatch,
 SUM(CASE WHEN ABS(lti-amt/inc)>0.0001 THEN 1 ELSE 0 END) lti_mismatch,
 SUM(CASE WHEN employment_type='Unemployed' AND emp>0 THEN 1 ELSE 0 END) unemployed_with_emp_len,
 CAST(AVG(CAST(loan_status AS float))*100 AS decimal(5,2)) default_rate_pct
FROM d;
```

**How to read it:**
- **`WITH d AS (...)`** is a CTE (a named temporary result). It converts the text columns to numbers ONCE and gives them short names (`age`, `emp`, `inc`...), so the main query is easier to read.
- **Each `SUM(CASE WHEN <problem> THEN 1 ELSE 0 END)`** counts the rows with one problem.
- **`emp > age - 14`** asks: did they start working before age 14? That is not realistic.
- **`hist > age - 16`** asks: does the credit history start before age 16?
- **`ABS(lpi - ROUND(amt/inc, 2)) > 0.011`** recalculates loan as a percent of income and compares it with the column provided. `ABS` gives the size of the difference, and 0.011 allows for normal rounding.
- **`AVG(loan_status)`** is the default rate. loan_status is 1 or 0, so its average is the share of 1s.

**Result:**

| age_over_100 | emp_over_60 | emp_gt_age_minus_14 | credhist_gt_age_minus_16 | income_over_1m | lpi_mismatch | lti_mismatch | unemployed_with_emp_len | default_rate_pct |
|---|---|---|---|---|---|---|---|---|
| 5 | 2 | 2 | 0 | 9 | 338 | 0 | 1421 | 21.82 |

**Key insight:** `loan_to_income_ratio` matches amount / income on EVERY row (0 mismatches), but `loan_percent_income` is off on 338 rows. So we trust `loan_to_income_ratio`.

### 5.6 Distinct values and category counts

```sql
SELECT loan_grade, COUNT(*) AS loans
FROM p01.raw_credit_risk_dataset_onyx_data_september_25_credit_risk_data
GROUP BY loan_grade
ORDER BY loan_grade;
```

`GROUP BY` makes one row per grade, and `COUNT(*)` counts the loans in each.

**Result:** A 10,777, B 10,451, C 6,458, D 3,626, E 964, F 241, G 64.

Swap `loan_grade` for any text column (`loan_intent`, `country`, `person_home_ownership`, `employment_type`) to see its values. That is how we spotted:
- upper-case codes like `DEBTCONSOLIDATION`
- the abbreviation `BC` next to full names like `Ontario`

And this checked geography:

```sql
SELECT DISTINCT country, state, city FROM p01.raw_credit_risk_dataset_onyx_data_september_25_credit_risk_data ORDER BY 1,2,3;
```

**Result:** 18 rows (3 countries x 3 states x 2 cities). Every city sits in exactly one state, so geography is clean.

**Honesty note:** the first quick profile (blank counts, distinct counts, min/max for every column at once) was done with a short pandas script. The SQL queries in 5.1 to 5.4 give the same numbers, and they are the ones to use and to show.

---

## 6. The staging view: 01_staging.sql, block by block

**Goal:** turn the all-text raw table into a typed, clean, flagged and banded view: `p01.stg_loans`.

### 6.1 The header and CREATE OR ALTER VIEW

```sql
USE PortfolioDB;
GO

CREATE OR ALTER VIEW p01.stg_loans
AS
```

- **`USE PortfolioDB`** makes sure we are in the right database.
- **`CREATE OR ALTER VIEW`** creates the view, or replaces it if it already exists. WHY: you can re-run the file as many times as you like while you improve it, with no "already exists" error. The file comment says "Safe to re-run" for this reason.

### 6.2 Step 1 of the view: `typed` (TRY_CAST and TRIM)

The view is built from 3 CTEs in a row: `typed`, then `flagged`, then `cleaned`. Each one builds on the one before, like steps in a recipe.

```sql
WITH typed AS (
    SELECT
        LTRIM(RTRIM(r.client_id))                                          AS client_id,
        TRY_CAST(NULLIF(LTRIM(RTRIM(r.person_age)), '')            AS INT)            AS person_age_raw,
        TRY_CAST(NULLIF(LTRIM(RTRIM(r.person_income)), '')         AS DECIMAL(12,2))  AS person_income,
        UPPER(LTRIM(RTRIM(r.person_home_ownership)))                       AS home_ownership_code,
        TRY_CAST(NULLIF(LTRIM(RTRIM(r.person_emp_length)), '')     AS DECIMAL(5,1))   AS emp_length_raw,
        ...
        TRY_CAST(NULLIF(LTRIM(RTRIM(r.loan_status)), '')           AS TINYINT)        AS is_default,
        ...
        CASE UPPER(LTRIM(RTRIM(r.cb_person_default_on_file))) WHEN 'Y' THEN 1 WHEN 'N' THEN 0 END
                                                                           AS has_prior_default,
        ...
    FROM p01.raw_credit_risk_dataset_onyx_data_september_25_credit_risk_data AS r
),
```

Read one line from the inside out: `TRY_CAST(NULLIF(LTRIM(RTRIM(r.person_age)), '') AS INT)`

1. **`RTRIM` / `LTRIM`** remove spaces at the right and left. `" 22 "` becomes `"22"`. WHY: a hidden space makes `"Rent "` and `"Rent"` look like two different categories.
2. **`NULLIF(..., '')`:** if the result is an empty string, make it NULL. WHY: SQL treats NULL as "unknown", so averages and counts ignore it correctly. An empty string is not unknown, it is text.
3. **`TRY_CAST(... AS INT)`:** convert to a whole number. WHY TRY_CAST and not CAST: `CAST('abc' AS INT)` crashes the whole query, while `TRY_CAST` returns NULL for that one bad value and carries on. The validation script then counts any such NULLs, so nothing slips through silently (we found 0).

**Choosing data types:**

| Type | Used for | Why |
|---|---|---|
| `INT` | age, term months, counts | whole numbers |
| `DECIMAL(12,2)` | money (income, loan amount) | exact to the cent; 12 digits in total, 2 after the point. FLOAT can store 0.1 as 0.0999999, which is bad for money totals |
| `DECIMAL(5,2)` | interest rate, e.g. 16.02 | |
| `DECIMAL(12,6)` | ratios | keeps 6 decimal places |
| `DECIMAL(9,6)` | latitude and longitude | |
| `TINYINT` | 0/1 values | smallest whole number type |

**Other points:**
- **`UPPER(...)` on codes:** it makes the label mapping in the final SELECT reliable, even if a value was typed as `rent` or `Rent`.
- **The prior default column:** Y/N text becomes 1/0, so you can average it.
- **Why the `_raw` names:** `person_age_raw` and `emp_length_raw` hold the value BEFORE cleaning. The clean versions come later, and keeping both means nothing is ever lost.

### 6.3 Step 2: `flagged` (the data quality flags)

```sql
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
```

- **`t.*`** means "all the columns from `typed`", plus the new flag columns.
- **Each flag is 1 (problem) or 0 (fine).** WHY flags instead of deleting rows: deleting 5,538 rows would change the default rate and the totals. Flags let the report decide. For example, a Power BI slicer can "show clean rows only" if needed, and you can count exactly how many rows each rule touched.
- **`t.person_income > 0`** in the last flag stops a divide-by-zero.
- **Using `IS NULL`, not `= NULL`:** in SQL, `x = NULL` is never true, even when x is NULL. You must write `IS NULL`.

### 6.4 Step 3: `cleaned` (applying the rules)

```sql
cleaned AS (
    SELECT
        f.*,
        CASE WHEN f.flag_age_invalid = 1 THEN NULL ELSE f.person_age_raw END          AS person_age,
        CASE WHEN f.flag_emp_length_invalid = 1 THEN NULL ELSE f.emp_length_raw END   AS emp_length_years
    FROM flagged AS f
)
```

**Rules R1 and R2:** if the flag is raised, the clean column becomes NULL. Otherwise it keeps the raw value.

**WHY NULL and not, say, the average age:** an invented value would look real in charts. NULL honestly says "unknown", and Power BI shows it as (Blank).

### 6.5 The final SELECT: labels with CASE

```sql
    CASE c.home_ownership_code
        WHEN 'RENT' THEN 'Rent' WHEN 'OWN' THEN 'Own'
        WHEN 'MORTGAGE' THEN 'Mortgage' WHEN 'OTHER' THEN 'Other'
        ELSE c.home_ownership_code
    END                                                                AS home_ownership,
```

`CASE value WHEN a THEN b` is a lookup: "if it is RENT, show Rent". The `ELSE c.home_ownership_code` is a safety net: an unexpected new code is shown as-is instead of disappearing, and the validation script would catch it as "unmapped".

The same pattern handles two other columns:
- **Loan intent:** `DEBTCONSOLIDATION` becomes `Debt Consolidation`.
- **State:**
  ```sql
  CASE c.state_code WHEN 'BC' THEN 'British Columbia' ELSE c.state_code END AS state,
  ```

**WHY:** labels are what the manager reads on the dashboard. `DEBTCONSOLIDATION` looks unprofessional.

### 6.6 Bands with CASE, and sort columns

```sql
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
        ...
        ELSE 6
    END                                                                AS age_band_sort,
```

- **This form of `CASE WHEN condition`** checks the conditions from top to bottom and stops at the first true one. So `< 30` only catches ages 25 to 29, because anything under 25 was already caught by the line above. ORDER MATTERS.
- **WHY bands:** a chart with 58 different ages is unreadable, while 6 age groups tell a story.
- **WHY a sort column:** Power BI sorts text alphabetically, so `100K-150K` would come before `25K-50K`. In Power BI, select `income_band`, then choose **Column tools > Sort by column > income_band_sort**, and the bands show in the right order.
- **How the band edges were chosen:** income cut points are near the quartiles (the 25th percentile is 38,500, the median is 55,000 and the 75th percentile is 79,200). Loan amount and interest rate use round numbers a manager understands.

### 6.7 The summary flags

```sql
    c.flag_age_invalid + c.flag_emp_length_invalid + c.flag_emp_length_missing
      + c.flag_income_outlier + c.flag_int_rate_missing
      + c.flag_unemployed_with_tenure + c.flag_lpi_rounding_mismatch  AS dq_flag_count,
    CASE WHEN ... = 0 THEN 0 ELSE 1 END                                AS dq_flag
FROM cleaned AS c;
GO
```

- **`dq_flag_count`** is how many problems a row has.
- **`dq_flag`** is 0 for a clean row and 1 for a row with any problem.

**Result:** 27,043 clean rows and 5,538 flagged.

### 6.8 The quick check at the end

```sql
SELECT COUNT(*) AS stg_rows, SUM(dq_flag) AS rows_with_any_flag FROM p01.stg_loans;
```

Every script ends with a tiny check, so you see straight away that it worked: 32,581 rows and 5,538 flagged.

---

## 7. The star schema: 02_star_schema.sql, block by block

### 7.1 Facts and dimensions (WHY)

- **A FACT table** holds the things you MEASURE: amounts, rates and the default flag. It has one row per event, which here is one row per loan.
- **A DIMENSION table** holds the things you SLICE BY: who, where and what kind. Its rows are descriptions.

Drawn out, it looks like a star:

```
                 dim_borrower
                      |
  dim_geography --- fact_loan --- dim_loan_product
```

**WHY Power BI loves this shape:**
1. **Simple relationships:** each dimension has one-to-many to the fact, filtering one direction. This is the setup Power BI is built for.
2. **Fast and small:** text such as "Debt Consolidation" is stored once in a small dimension, not 32,581 times.
3. **Simple DAX:** measures like `Default Rate = AVERAGE(fact_loan[is_default])` work with every slicer automatically.
4. **It is what employers expect.** "I built a star schema" is a standard interview topic.

### 7.2 Grain (the most important word)

The **grain** is what ONE row means. Decide it first, for every table:

| View | Grain | Rows |
|---|---|---|
| fact_loan | one loan | 32,581 |
| dim_borrower | one client | 32,581 |
| dim_geography | one city | 18 |
| dim_loan_product | one intent x grade x term combination that exists | 166 |

### 7.3 dim_geography and surrogate keys

```sql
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
```

- **The inner query** (`GROUP BY country, state, city`) shrinks 32,581 rows to 18, one per city. `MAX(city_latitude)` simply picks the latitude; each city has only one, and we checked that.
- **`DENSE_RANK() OVER (ORDER BY country, state, city)`** gives each city a number from 1 to 18, in alphabetical order. This number is the **surrogate key**: a simple whole number that stands for the row.

**WHY a surrogate key:** joining on one small number is faster and simpler than joining on three text columns (country + state + city). It also keeps your Power BI relationships to a single column.

**WHY DENSE_RANK:** it gives the same number to identical values and has no gaps. Because the inner query already made the cities unique, every city simply gets its own number.

### 7.4 dim_loan_product

```sql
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
```

- **`SELECT DISTINCT`** lists each combination once. In theory there could be 6 x 7 x 4 = 168, but only 166 actually exist in the data.
- **`grade_tier`** groups the 7 grades into 4 risk tiers that a manager understands.
- **`loan_term_label`** turns 36 into "36 months" for nicer chart labels.
- **WHY combine the three into one dimension:** they all describe "what kind of loan", and the combination table is small (166 rows).

### 7.5 dim_borrower, and why it is per client

```sql
CREATE OR ALTER VIEW p01.dim_borrower
AS
SELECT
    ROW_NUMBER() OVER (ORDER BY s.client_id) AS borrower_key,
    s.client_id,
    s.person_age,
    s.age_band,
    ...
    CASE s.has_prior_default WHEN 1 THEN 'Yes' WHEN 0 THEN 'No' END AS prior_default_on_file,
    s.credit_history_years,
    s.credit_history_band,
    s.dq_flag
FROM p01.stg_loans AS s;
GO
```

- **`ROW_NUMBER()` and not `DENSE_RANK()`:** each client is already unique, so we just number them 1 to 32,581.
- **WHY one row per client and not a "profile" combination:** a combination of age band x gender x marital status x education x home ownership x employment x income band would have about 20,000 possible combinations. A dimension that big gains nothing over a client-level one and is harder to explain. A per-client dimension also lets you look up any single customer.

### 7.6 Why there is no date dimension

The data has NO date column: no application date, no default date. A date dimension would have nothing to join to. That is why we cannot show trends over time, and the audit says so in "What the data cannot answer". Being clear about this limit is itself a senior skill.

### 7.7 fact_loan

```sql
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
    ...
    s.is_default,
    CASE WHEN s.is_default = 1 THEN s.loan_amount ELSE 0 END AS defaulted_amount,
    ...
FROM p01.stg_loans AS s
JOIN p01.dim_borrower     AS b ON b.client_id = s.client_id
JOIN p01.dim_geography    AS g ON g.country = s.country AND g.state = s.state AND g.city = s.city
JOIN p01.dim_loan_product AS p ON p.loan_intent = s.loan_intent
                              AND p.loan_grade = s.loan_grade
                              AND p.loan_term_months = s.loan_term_months;
GO
```

- **WHY the fact JOINS to the dimensions to get its keys:** the key numbers are created inside the dimension views. If the fact computed its own DENSE_RANK separately, one small difference could make the numbers drift apart. Looking them up from the dimensions guarantees every key in the fact exists in its dimension.
- **`JOIN` (an inner join)** keeps only rows that match. If a row failed to match, it would silently vanish from the fact. That is exactly why the validation compares the fact row count with raw: 32,581 = 32,581 proves nothing vanished.
- **`defaulted_amount`** is the loan amount if the loan defaulted, otherwise 0. `SUM(defaulted_amount)` gives "money in defaulted loans" directly. Remember it is the ORIGINAL loan amount, not the actual loss, because we have no repayment data.
- **`loan_id` is a "degenerate key":** an ID that lives in the fact with no dimension of its own.
- **Bands kept in the fact:** loan amount, rate and ratio bands describe the LOAN, so they stay in the fact for slicing.

---

## 8. Validation

**WHY:** every transformation is a chance to lose rows (an inner join that does not match) or double count them (a join that matches twice). A senior PROVES the final numbers equal the source. And the proof is stronger when it comes from a completely different tool, because a mistake in SQL logic would not repeat itself in pandas.

### 8.1 03_validation.sql

**Part 1: reconciliation.** Store each total in a variable, then compare:

```sql
DECLARE @raw_rows INT, @stg_rows INT, @fact_rows INT;
...
SELECT @raw_rows = COUNT(*),
       @raw_def  = AVG(CAST(TRY_CAST(loan_status AS INT) AS DECIMAL(9,6))),
       @raw_amt  = SUM(TRY_CAST(loan_amnt AS DECIMAL(18,2)))
FROM p01.raw_credit_risk_dataset_onyx_data_september_25_credit_risk_data;
...
SELECT 'row count'               AS check_name,
       ...
       CASE WHEN @raw_rows = 32581 AND @stg_rows = @raw_rows AND @fact_rows = @raw_rows
            THEN 'PASS' ELSE 'FAIL' END AS result
```

- **`DECLARE @name TYPE`** creates a variable, which is a box that holds one value.
- **`SELECT @raw_rows = COUNT(*)`** puts the answer into the box.
- **The `CASE ... THEN 'PASS' ELSE 'FAIL'`** prints a verdict, so you do not have to compare numbers by eye.

**Part 2: orphan keys.**

```sql
SELECT 'orphan borrower_key' AS check_name, COUNT(*) AS bad_rows,
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END AS result
FROM p01.fact_loan f LEFT JOIN p01.dim_borrower d ON d.borrower_key = f.borrower_key
WHERE d.borrower_key IS NULL
```

- **`LEFT JOIN`** keeps EVERY fact row, even those with no matching dimension row. For those, the dimension columns come back NULL.
- **`WHERE d.borrower_key IS NULL`** keeps only those non-matching rows, which are the orphans. There must be 0. An orphan would show up in Power BI as a (Blank) category.

**Part 2 also checks duplicate keys:**

```sql
SELECT 'duplicate geography_key', COUNT(*) - COUNT(DISTINCT geography_key), ...
FROM p01.dim_geography
```

If the total count minus the distinct count is greater than 0, some key appears twice. That would break the one-to-many relationship in Power BI.

**Part 3: cast failures.** For each column, count rows where raw HAD a value but the typed column is NULL:

```sql
SUM(CASE WHEN r.person_income <> '' AND s.person_income IS NULL THEN 1 ELSE 0 END)
```

This catches any value that `TRY_CAST` could not convert. **Result:** 0.

**Part 4: unmapped labels.** Any label outside the expected list fails, which catches a new code that the CASE mapping does not know.

**Part 5: flag counts.** These are the numbers used in the audit.

**Our results:**
- Rows: 32,581 in raw, staging and fact
- Default rate: 21.82%
- Total loan amount: 312,431,300 at every layer
- Orphans, duplicate keys, cast failures and unmapped labels: all 0

Every check shows PASS.

### 8.2 validate_totals.py (the independent check)

Run it from the repo folder with the venv active:

```
python projects\01-banking-fintech\p01-credit-risk\python\validate_totals.py
```

What it does, section by section:

```python
XLSX = next(PROJECT.glob("data/raw/**/Credit_Risk_Dataset_Onyx_Data_September_25.xlsx"), None)
```

Finds the ORIGINAL Excel file. It does not read SQL here, on purpose.

```python
sheets = pd.read_excel(XLSX, sheet_name=None)
data_sheet = next(name for name, df in sheets.items() if "loan_status" in df.columns)
df = sheets[data_sheet]

py = {
    "row count": len(df),
    "defaults": int(df["loan_status"].sum()),
    "default rate %": round(df["loan_status"].mean() * 100, 2),
    "total loan amount": float(df["loan_amnt"].sum()),
    "defaulted loan amount": float(df.loc[df["loan_status"] == 1, "loan_amnt"].sum()),
    "distinct clients": df["client_ID"].nunique(),
}
```

- **The data sheet:** it reads all sheets and picks the one with a `loan_status` column, so it does not rely on the sheet name.
- **The totals:** it computes 6 headline numbers with pandas.
  - `df.loc[df["loan_status"] == 1, "loan_amnt"]` means "loan amounts of the rows where loan_status is 1".

```python
with pyodbc.connect(CONN, readonly=True) as con:
    row = con.cursor().execute("""
        SELECT COUNT(*), SUM(CAST(is_default AS INT)), ...
        FROM p01.fact_loan
    """).fetchone()
```

Gets the same 6 numbers from the finished fact view. `readonly=True` means this script can never change the database.

```python
for k in py:
    ok = abs(py[k] - sql[k]) < 0.005
```

Compares each pair, allowing for tiny rounding (under half a cent). It prints PASS or FAIL, and the script ends with an error code if anything fails.

**Our output:**

```
check                        python (xlsx)   sql (fact_loan)  result
row count                        32,581.00         32,581.00  PASS
defaults                          7,108.00          7,108.00  PASS
default rate %                       21.82             21.82  PASS
total loan amount           312,431,300.00    312,431,300.00  PASS
defaulted loan amount        77,125,375.00     77,125,375.00  PASS
distinct clients                 32,581.00         32,581.00  PASS
------------------------------------------------------------------
ALL CHECKS PASS
```

**What to say in an interview:** "I reconcile every layer in SQL, and then independently recompute the headline totals from the source file in Python. Both agree to the cent."

---

## 9. Practice exercises

Try each one in SSMS before looking at the answers at the end. Hints are given with each task.

**Exercise 1. Default rate by country.**
Show loans, defaults and default rate % per country.
*Hint:* join `p01.fact_loan` to `p01.dim_geography` on `geography_key`, `GROUP BY country`, and use `AVG(CAST(is_default AS DECIMAL(9,6))) * 100`.

**Exercise 2. Default rate by grade, in grade order.**
*Hint:* join to `dim_loan_product`. Order by `loan_grade_sort`, which also means you need it in the `GROUP BY`.

**Exercise 3. Top 3 loan intents by defaulted amount.**
*Hint:* `SUM(defaulted_amount)`, `TOP 3`, `ORDER BY ... DESC`.

**Exercise 4. Does a previous default matter?**
Default rate for borrowers with and without a prior default on file.
*Hint:* the column is `prior_default_on_file` in `dim_borrower`.

**Exercise 5. Default rate by loan-to-income band.**
*Hint:* `lti_band` is in the fact itself, so no join is needed. To order the bands correctly, `ORDER BY MIN(loan_to_income_ratio)`.

**Exercise 6. Write a new band.**
Write a query that puts `open_accounts` into bands 0-3, 4-7, 8-11 and 12+, and counts the loans in each.
*Hint:* a `CASE WHEN` with `<=`. You must repeat the same CASE in the GROUP BY.

**Exercise 7. Write an orphan check.**
Check that every `loan_product_key` in `fact_loan` exists in `dim_loan_product`.
*Hint:* `LEFT JOIN` plus `WHERE ... IS NULL`. The answer must be 0.

**Exercise 8. Are missing interest rates a hidden risk signal?**
Count the loans with a missing interest rate, and their default rate. Compare with the overall 21.82%.
*Hint:* `WHERE flag_int_rate_missing = 1`.

---

### Answers (try first!)

**Answer 1**
```sql
SELECT g.country, COUNT(*) AS loans, SUM(f.is_default) AS defaults,
       CAST(AVG(CAST(f.is_default AS DECIMAL(9,6))) * 100 AS DECIMAL(5,2)) AS default_rate_pct
FROM p01.fact_loan f
JOIN p01.dim_geography g ON g.geography_key = f.geography_key
GROUP BY g.country
ORDER BY default_rate_pct DESC;
```
**Result:**
- USA: 10,852 loans, 2,372 defaults, 21.86%
- Canada: 10,785 loans, 2,358 defaults, 21.86%
- UK: 10,944 loans, 2,378 defaults, 21.73%

**Insight:** country makes almost no difference. That is itself a finding worth reporting, and it suggests geography was assigned at random in this dataset.

**Answer 2**
```sql
SELECT p.loan_grade, COUNT(*) AS loans,
       CAST(AVG(CAST(f.is_default AS DECIMAL(9,6))) * 100 AS DECIMAL(5,2)) AS default_rate_pct
FROM p01.fact_loan f
JOIN p01.dim_loan_product p ON p.loan_product_key = f.loan_product_key
GROUP BY p.loan_grade, p.loan_grade_sort
ORDER BY p.loan_grade_sort;
```
**Result:** A 9.96%, B 16.28%, C 20.73%, **D 59.05%**, E 64.42%, F 70.54%, G 98.44%.

**Insight:** there is a cliff between C and D. This is the headline story.

**Answer 3**
```sql
SELECT TOP 3 p.loan_intent, SUM(f.defaulted_amount) AS defaulted_amount,
       CAST(AVG(CAST(f.is_default AS DECIMAL(9,6))) * 100 AS DECIMAL(5,2)) AS default_rate_pct
FROM p01.fact_loan f
JOIN p01.dim_loan_product p ON p.loan_product_key = f.loan_product_key
GROUP BY p.loan_intent
ORDER BY defaulted_amount DESC;
```
**Result:**
- Medical: 18,146,000 (26.70%)
- Debt Consolidation: 16,561,650 (28.59%)
- Education: 12,156,450 (17.22%)

**Answer 4**
```sql
SELECT b.prior_default_on_file, COUNT(*) AS loans,
       CAST(AVG(CAST(f.is_default AS DECIMAL(9,6))) * 100 AS DECIMAL(5,2)) AS default_rate_pct
FROM p01.fact_loan f
JOIN p01.dim_borrower b ON b.borrower_key = f.borrower_key
GROUP BY b.prior_default_on_file;
```
**Result:**
- Yes: 5,745 loans, 37.81%
- No: 26,836 loans, 18.39%

Borrowers with a past default fail about twice as often.

**Answer 5**
```sql
SELECT lti_band, COUNT(*) AS loans,
       CAST(AVG(CAST(is_default AS DECIMAL(9,6))) * 100 AS DECIMAL(5,2)) AS default_rate_pct
FROM p01.fact_loan
GROUP BY lti_band
ORDER BY MIN(loan_to_income_ratio);
```
**Result:**
- Under 10%: 11.50%
- 10-20%: 14.60%
- 20-30%: 21.34%
- **30-40%: 63.99%**
- 40%+: 74.56%

There is a second cliff at 30% of income, which is a strong candidate for a lending policy rule.

**Answer 6**
```sql
SELECT CASE WHEN open_accounts <= 3 THEN '0-3'
            WHEN open_accounts <= 7 THEN '4-7'
            WHEN open_accounts <= 11 THEN '8-11'
            ELSE '12+' END AS open_accounts_band,
       COUNT(*) AS loans
FROM p01.fact_loan
GROUP BY CASE WHEN open_accounts <= 3 THEN '0-3'
              WHEN open_accounts <= 7 THEN '4-7'
              WHEN open_accounts <= 11 THEN '8-11'
              ELSE '12+' END
ORDER BY open_accounts_band;
```
**Result:** 0-3: 6,454; 12+: 8,782; 4-7: 8,578; 8-11: 8,767.

Notice that "12+" sorts second, because text is sorted alphabetically. That is exactly why the staging view has sort columns.

**Answer 7**
```sql
SELECT COUNT(*) AS orphan_rows
FROM p01.fact_loan f
LEFT JOIN p01.dim_loan_product d ON d.loan_product_key = f.loan_product_key
WHERE d.loan_product_key IS NULL;
```
**Result:** 0.

**Answer 8**
```sql
SELECT COUNT(*) AS loans, SUM(is_default) AS defaults,
       CAST(AVG(CAST(is_default AS DECIMAL(9,6))) * 100 AS DECIMAL(5,2)) AS default_rate_pct
FROM p01.fact_loan
WHERE flag_int_rate_missing = 1;
```
**Result:** 3,116 loans, 644 defaults, 20.67%.

This is close to the overall 21.82%, so the missing rates look random, not a hidden risk signal. That supports filling them by grade later in Python.

---

## 10. Glossary

| Term | Meaning |
|---|---|
| **Database** | A container for tables and views. Ours is `PortfolioDB`. |
| **Schema** | A folder inside a database. Each project has one (`p01`, `p02` ...) so projects never clash. `meta` holds the shared log tables. |
| **Table** | Stores data in rows and columns. Our raw data is in tables. |
| **View** | A saved query that looks like a table but stores no data. It reads fresh from its source every time. |
| **CTE** | Common Table Expression: `WITH name AS (...)`, a named temporary result used inside one query to break it into readable steps. |
| **NULL** | "Unknown / no value". Not the same as 0 or an empty string. Test it with `IS NULL`, never `= NULL`. |
| **Empty string `''`** | A text value with nothing in it. The raw layer stores blanks this way, and staging turns them into NULL with `NULLIF`. |
| **TRY_CAST** | Converts a value to another type, returning NULL instead of an error if it cannot. |
| **TRIM / LTRIM / RTRIM** | Remove spaces from both ends / the left / the right of text. |
| **CASE** | SQL's IF: returns different values depending on conditions. Checked from top to bottom; the first true condition wins. |
| **Grain** | What one row of a table represents (one loan, one city ...). Always decide it first. |
| **Fact table** | The central table of measurable events (loans), with numbers and keys. |
| **Dimension table** | A table of descriptions used to filter and group the fact (borrower, geography, product). |
| **Star schema** | One fact in the middle and dimensions around it, linked by keys. The shape Power BI works best with. |
| **Surrogate key** | A simple number made up to identify a dimension row (`geography_key`). It has no business meaning. |
| **Natural key** | A key that comes from the data itself (`client_id`, or country + state + city). |
| **Degenerate key** | An ID kept in the fact with no dimension of its own (`loan_id`). |
| **DENSE_RANK / ROW_NUMBER** | Window functions that number rows. DENSE_RANK gives equal values the same number. ROW_NUMBER gives every row a new number. |
| **JOIN (inner join)** | Combines two tables and keeps only rows that match in both. |
| **LEFT JOIN** | Keeps every row from the left table, with NULLs where the right table has no match. Used to find orphans. |
| **Orphan** | A fact row whose key has no matching dimension row. It shows as (Blank) in Power BI. |
| **GROUP BY** | Makes one result row per group, with totals such as COUNT, SUM and AVG. |
| **HAVING** | A filter applied AFTER grouping (WHERE filters before grouping). |
| **Default rate** | Defaults divided by loans. Here it is the average of `is_default`, because it is 1 or 0. |
| **Flag** | A 1/0 column marking a row with a specific data issue. |
| **Band** | A group of values (age 25-29) used to make charts readable. |
| **Venv** | A private set of Python packages for one project. |
| **ETL / ELT** | Extract, Transform, Load: the general name for moving and cleaning data. Ours is ELT: we load raw first, then transform in SQL. |
| **Reconciliation** | Proving that totals match between layers or systems. |
| **GO** | Not SQL. It tells SSMS and sqlcmd to send the batch above it to the server. |
| **sqlcmd** | A command-line tool that runs .sql files, e.g. `sqlcmd -S localhost -E -C -i file.sql` (`-E` = Windows login, `-C` = trust the certificate). |
