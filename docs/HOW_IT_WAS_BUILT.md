# How it was built: Nova Bank credit risk, end to end

This document explains every stage of the project. For each stage it covers what was done, why, the exact rules used, and how the result was checked. The deeper, beginner-friendly walkthroughs are linked at each step.

| Document | What is in it |
|---|---|
| [data_audit.md](data_audit.md) | Every data issue found, its row count and the rule applied |
| [SQL_QUERIES.md](SQL_QUERIES.md) | Every SQL script, block by block, with its result |
| [model_results.md](model_results.md) | The PD model: method, drivers, deciles, limits |

---

## Stage 0. Frame the problem

**Input:** the challenge brief ([`source/Credit Risk Analytics Challenge Brief.docx`](source)).

**Decisions**
- The audience is a bank's credit and lending leadership. They need to know **who defaults, why, and what a policy change would do.** A descriptive dashboard alone would not answer the last part, so the plan included a predictive score and a what-if page from the start.
- Each brief question was written down first, and the work was not "done" until each one had a page, a visual and a number (the answers are in the [README](../README.md#3-answers-from-the-dashboard)).

**Architecture**

```
Excel (Onyx Data)
   |  python/load_to_sql.py         (as text, logged)
   v
SQL Server  p01.raw_*  -->  p01.stg_loans  -->  fact_loan + 3 dimensions   (views)
                                                   |
                                 python/credit_scoring.py --> p01.model_scores
                                                   |
                                     Power BI (import, PBIP)  --> report + phone layout
```

**Why this stack:** SQL Server keeps every cleaning rule visible and re-runnable. Python is the right tool for a statistical model. Power BI is what the business actually uses. Each layer does only the job it is best at.

---

## Stage 1. Get and load the data

1. I downloaded the challenge zip into `data/raw/`. The challenge brief from the zip was moved to `docs/source/`, because it is not data.
2. I created the database with `sql/00_setup.sql`: `PortfolioDB`, schema `p01`, and `meta.load_log`.
3. `python/load_to_sql.py` reads **every sheet as text** and writes `p01.raw_*` tables. It adds `_source_file` and `_loaded_at`, counts the rows back in SQL, and logs the load.

**Why load as text:** if the loader guesses types, it silently changes values (a blank becomes 0, " 9.5" fails, "123" stays as an age). Loading as text means **all typing and cleaning happens in one visible SQL view**, where it can be reviewed.

**Check:** 32,581 rows and 29 columns loaded, the same as the Excel file.

---

## Stage 2. Audit the data (profiling)

Before any cleaning, I profiled every column in SSMS: row counts, unique IDs, duplicates, blanks, minimum and maximum, distinct values, and cross-field logic. The queries, each with its result, are in [`sql/00b_profiling.sql`](../sql/00b_profiling.sql).

**What I found** (full table in [data_audit.md](data_audit.md))

| # | Issue | Rows | Rule |
|---|---|---|---|
| R1 | Age over 100 (123, 144) | 5 | NULL, keep raw value, flag |
| R2 | Employment length over 60 or more than age minus 14 | 2 | NULL, keep raw value, flag |
| R3 | Employment length blank | 895 | Keep NULL, flag |
| R4 | Income over 1M (max 6M) | 9 | Keep, flag as outlier |
| R5 | Interest rate blank | 3,116 (9.6%) | Keep NULL in SQL, impute by grade in Python, flag |
| R6 | "Unemployed" with tenure | 1,421 | Keep (read as previous job), flag |
| R7 | `loan_percent_income` does not match amount / income | 338 | Use `loan_to_income_ratio` instead, flag |
| R8 | `other_debt`, debt-to-income, utilisation are simulated (the dictionary says so) | all | Keep, and label as simulated wherever used |
| R9 | State "BC" while the others are full names | 3,679 | Rename to British Columbia |
| R10 | Labels in upper case | all | Title case |

**What the data cannot answer:** there are no dates, no payments, no recoveries and no rejected applications. So there is no trend or vintage analysis and no real loss, and the "approval" analysis can only show who to stop lending to. These limits are stated on the dashboard and in the README rather than hidden.

**Principle:** never delete a row. Every issue is **flagged**, so totals always reconcile to the source and any analysis can include or exclude flagged rows.

---

## Stage 3. Clean and shape: the staging view

`sql/01_staging.sql` creates `p01.stg_loans` as one view with three CTEs. The full code and explanation are in [SQL_QUERIES.md section 2](SQL_QUERIES.md#2-staging-sql01_stagingsql).

1. **`typed`:** `TRY_CAST(NULLIF(LTRIM(RTRIM(x)), '') AS type)` for every column. A bad value becomes NULL instead of breaking the query, and validation then proves there were no bad values.
2. **`flagged`:** one 0/1 flag column per audit rule.
3. **`cleaned`:** applies R1 and R2, keeping the raw values in `*_raw` columns.
4. **Final SELECT:**
   - title-case labels and the BC fix;
   - **reporting bands** for age, income, loan amount, interest rate, loan-to-income, debt-to-income and credit history, each with a `*_sort` column so Power BI shows "Under 10%" before "10-20%";
   - `dq_flag_count` and `dq_flag`.

**Why bands are made in SQL and not in DAX:** they are business definitions, so they belong in one place. SQL, Python and Power BI all then use the same cut points.

**Result:** 32,581 rows. 5,538 have at least one flag, and 27,043 are clean.

---

## Stage 4. Model the data: the star schema

`sql/02_star_schema.sql` builds four views ([SQL_QUERIES.md section 3](SQL_QUERIES.md#3-star-schema-sql02_star_schemasql)):

| View | Grain | Key | Rows |
|---|---|---|---|
| `fact_loan` | one loan | `loan_id` (degenerate) + 3 foreign keys | 32,581 |
| `dim_borrower` | one client | `borrower_key` (ROW_NUMBER) | 32,581 |
| `dim_geography` | one city | `geography_key` (DENSE_RANK) | 18 |
| `dim_loan_product` | intent x grade x term that exists | `loan_product_key` (DENSE_RANK) | 166 |

**Decisions**
- **Star, not one flat table:** slicers on small dimensions are fast and clear, measures stay simple, and the model reads like the business ("loans by borrower, by place, by product").
- **The fact joins back to each dimension on its natural attributes** to get the keys. This guarantees that there are no orphan keys, and validation proves it.
- **`defaulted_amount`** is the loan amount when the loan defaulted. It is labelled "not the actual loss", because there are no recoveries.
- **No date dimension:** the source has no dates. I did not create a fake one.

![SQL schema](images/sql_schema.png)

---

## Stage 5. Validate

`sql/03_validation.sql` prints PASS or FAIL for:
- row count, default rate and total amount (raw = staging = fact);
- orphan and duplicate keys;
- cast failures;
- unmapped labels.

`python/validate_totals.py` reconciles the same totals against the **Excel file directly**, so the check does not depend on SQL. In Power BI the KPI cards show the same numbers (32,581 loans, 21.82%, $312.4M, $77.1M).

Every check passed ([SQL_QUERIES.md section 4](SQL_QUERIES.md#4-validation-sql03_validationsql)).

---

## Stage 6. Predict: the probability of default (PD) model

`python/credit_scoring.py`, explained in full in [model_results.md](model_results.md).

| Step | Choice | Why |
|---|---|---|
| Algorithm | Logistic regression | Explainable to a credit committee: each driver has a direction and an odds ratio. This is the industry standard for scorecards |
| Split | 70/30, stratified on default, seed 42 | The test set keeps the same 21.8% default rate, and the result can be reproduced |
| Missing interest rate | Median rate of the same grade, plus a "was missing" flag | Rate depends on grade. The flag lets the model learn if "missing" itself means something |
| Income | Log transform | Income is very skewed; log stops a few millionaires dominating |
| Categories | One-hot encoded | Standard for logistic regression |
| Left out | Gender and marital status | Fair lending: these must not drive credit decisions |
| Left out | Simulated debt fields and the duplicate `loan_percent_income` | Simulated data should not drive a real decision rule |

**Result**
- Test AUC **0.874**, train 0.869, so the model is not over-fitting. Gini 0.747.
- The average predicted PD is 21.87%, against an actual 21.82%.
- Across the deciles, the actual default rate climbs from **1.4%** (decile 1) to **83.8%** (decile 10).

**Output:** `p01.model_scores` holds one PD and decile per loan, and Power BI uses it for the what-if.

**Honest limits:** the data has no dates, so there is no out-of-time test. The data only has granted loans, so the model learns only from approved borrowers. Grade already contains the bank's own view of risk.

---

## Stage 7. The Power BI semantic model

Saved as **PBIP**: the report is in PBIR and the model is in TMDL, both plain text, so every change can be reviewed in git. The model connects to SQL Server in import mode.

![Power BI model](images/powerbi_model.jpg)

- **Relationships:** each dimension filters `fact_loan` one-to-many, in a single direction. `model_scores` joins one-to-one on loan ID.
- **Hidden:** the keys and the sort columns. Each band column is sorted by its `*_sort` column.
- **`_Measures` table:** 89 measures in 8 display folders. Anything that answered no brief question (a Rate / Loans / Amount toggle, data-quality measures, a borrower drill-through page and a custom tooltip page) was removed, so every measure serves a question:

| Folder | Examples | Purpose |
|---|---|---|
| 1 Portfolio | Loan Count, Total Loans, Avg Loan Amount | Size of the book |
| 2 Risk | Defaults, Default Rate, Defaulted Amount, Avg Interest Rate | Risk |
| 3 Model | Avg PD | Model check against the actual rate |
| 4 Approval Policy | Approval Rate, Approved Volume, Defaults Avoided, Default Rate of Approved, Good Loans Declined, Volume Lost | The what-if |
| 6 Headlines | Dynamic sentences under each page title, chart titles | Story |
| 7 Icons | Status (good / watch / bad), status colour, SVG icon | Conditional formatting |
| 8 KPI Context | Book benchmarks and "vs book" lines | Comparison context on every KPI |
| 10 Drivers | Driver Loans, Driver Default Rate, Driver Lift | Q1 and "factors that matter most": lift of every group on the Default Drivers page |

**Key DAX patterns**
- **Default rate:** `DIVIDE([Defaults], [Loan Count])`. `DIVIDE` avoids divide-by-zero errors.
- **What-if:** the `Approval Cut-off` table is `GENERATESERIES(0, 100, 1) / 100`, and the slider sets `[Approval Cut-off Value] = SELECTEDVALUE(..., 0.5)`. Then, for example:
  `Defaults Avoided = CALCULATE([Defaults], KEEPFILTERS(model_scores[PD Score] > [Approval Cut-off Value]))`.
  `KEEPFILTERS` keeps the user's slicers active, so the what-if works for any segment.
- **Benchmark against the whole book:** `CALCULATE([Default Rate], REMOVEFILTERS())` gives the "vs book" lines, for example "+2.1 pts vs book 21.8%".
- **Status and colour:** a status measure returns 1, 2 or 3. One colour measure drives the value colour, the context line and the SVG icon, so they can never disagree.
- **Driver lift:** a disconnected `driver_lift` table lists every factor and group. `SWITCH` on the selected factor applies the matching filter with `KEEPFILTERS`, so `[Driver Default Rate] / [Default Rate]` gives each group's lift against whatever the slicers select.

Every measure has a description in the model (`powerbi/p01_credit_risk.SemanticModel/definition/tables/_Measures.tmdl`), so hovering it in Power BI Desktop explains what it does.

---

## Stage 8. Report design and UX

**Goal:** an app-like report that a lending manager can use without training, on a laptop or a phone.

| Decision | Why |
|---|---|
| Left navigation rail with icons, plus a slim header and a filter bar | It feels like an app. Users always know where they are and can move in one click |
| One accent colour (navy and teal); red only for "worse than average" | Colour carries meaning instead of decoration |
| KPI tiles: name, value, status icon and a "vs book" line | A number alone has no meaning. The comparison tells the user whether it is good or bad |
| Dynamic headline under each title | The page states its own conclusion ("Grades D to G default at 61.2%...") |
| A "?" help icon on every visual | It explains what the visual shows, inside the report |
| Every visual titled with the brief question it answers ("Q7. Which loan grades are safer or riskier?") | The report stays inside the brief, and a reader can find each answer at a glance |
| Default Drivers page built from plain DAX, not the Key Influencers AI visual | Key Influencers does not run in Publish to web. A disconnected `driver_lift` table (68 groups across 14 factors, including loan size and interest rate) and `SWITCH` + `KEEPFILTERS` measures give the same ranking as lift (group default rate / book rate), respond to the slicers, and add the PD model's odds ratios |
| Approval Policy: a slider that opens at 50%, with "What changes at this cut-off" tiles | The policy trade-off can be seen in one place |
| Phone layout for every page | Managers check numbers on their phones |
| Native visuals only | No licences needed and no custom-visual risk |
| Honest titles ("country barely matters") | The report should not invent a story the data does not support |

The report is saved as a Power BI Project (PBIP): every page and visual is a readable JSON file (PBIR) and the model is TMDL text, so each design change shows up as a reviewable diff in git.

| | |
|---|---|
| ![Overview](images/01_executive_overview.jpg) | ![Risk Drivers](images/02_risk_drivers.jpg) |
| ![Default Drivers](images/03_default_drivers.jpg) | ![Approval Policy](images/04_approval_policy.jpg) |

---

## Stage 9. Answer the brief and cross-check

- `sql/04_business_questions.sql` answers every brief question directly in SQL. Every result matches the Power BI report ([SQL_QUERIES.md section 6](SQL_QUERIES.md#6-business-questions-sql04_business_questionssql)).
- The [README](../README.md#3-answers-from-the-dashboard) answers each question with its page and number.
- The README turns the numbers into answers and recommendations with an estimated impact.

---

## Stage 10. Publish

- The `.pbix` is saved from the PBIP for anyone to open in Power BI Desktop, and it was also published to the Power BI service.
- The report was then shared publicly with Power BI "Publish to web": [View the live interactive report](https://app.powerbi.com/view?r=eyJrIjoiYzI5ZjY1NzgtMGVkOS00NmNlLThmNTEtZWRmZTZkYzJmZjY2IiwidCI6ImY0MzFkYTgxLWIyYmQtNGRiNC1iNjk3LTNhOTUzYzA5MDk0NSJ9).
- The repo holds:
  - the data with its source and credit;
  - all SQL and Python;
  - the PBIP source and the `.pbix`;
  - the screenshots and this documentation.
- Local-only files are kept out by `.gitignore`: report backups, the Power BI cache, the virtual environment and the duplicate zip.
