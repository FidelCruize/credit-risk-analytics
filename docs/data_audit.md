# p01 Credit Risk (Nova Bank): Data Audit

Audit date: 13 Dec 2026. Author: Fidel (FidelCruize).

This document records where the data came from, what is in it, every issue found, the rule applied to each issue, and what the data cannot answer. Every number below was produced by `sql/03_validation.sql` and checked independently by `python/validate_totals.py`.

---

## 1. Source

| Item | Value |
|---|---|
| Provider | Onyx Data, DataDNA Challenge, September 2025 (Credit Risk Analytics) |
| Download | Public "Download Dataset" link on the challenge page at datadna.onyxdata.co.uk |
| Zip file | `DataDNA-Dataset-Challenge-Credit-Risk-Analytics-Dataset-September-2025.zip` (8.0 MB) |
| Data file | `Credit_Risk_Dataset_Onyx_Data_September_25.xlsx` (6.4 MB) |
| Sheets | `Credit Risk Data` (the loans) and a data dictionary sheet |
| Other files in the zip | Challenge brief (.docx), READ ME (.txt), two ZoomCharts PDFs. The brief is kept in `docs/source/`; the others are entry instructions and marketing, so they are left out |
| Business context | Nova Bank lends personal, medical, education and business loans in the USA, UK and Canada and wants to balance growth against default risk |

## 2. Size and grain

| Table | Rows | Columns |
|---|---|---|
| `p01.raw_..._credit_risk_data` | 32,581 | 29 |
| `p01.raw_..._data_dictionary` | 29 | 2 |

- **Grain:** one row per loan applicant. `client_ID` is unique (32,581 distinct values), so it is one loan per client.
- **Duplicates:** 0 duplicate IDs, 0 fully duplicated rows, and 0 duplicates even when the ID is ignored.
- **Headline figures (validated):**
  - 7,108 defaults, a default rate of 21.82%.
  - Total loan amount of 312,431,300.
  - Defaulted loan amount of 77,125,375.

## 3. Data dictionary summary

| Group | Columns |
|---|---|
| Identifier | client_ID |
| Borrower | person_age, gender, marital_status, education_level, person_income, person_home_ownership, employment_type, person_emp_length |
| Credit bureau | cb_person_default_on_file (Y/N), cb_person_cred_hist_length, open_accounts, past_delinquencies, credit_utilization_ratio |
| Loan | loan_intent, loan_grade (A to G), loan_amnt, loan_int_rate, loan_term_months (12/24/36/60), loan_percent_income, loan_to_income_ratio |
| Debt | other_debt, debt_to_income_ratio |
| Geography | country (3), state (9), city (18), city_latitude, city_longitude |
| Target | loan_status (1 = default, 0 = non-default) |

**Distributions at a glance:**
- **Country:** UK 10,944, USA 10,852, Canada 10,785. There are 3 states per country and 2 cities per state.
- **Grade:** A 10,777, B 10,451, C 6,458, D 3,626, E 964, F 241, G 64.
- **Intent:** Education 6,453, Medical 6,071, Venture 5,719, Personal 5,521, Debt Consolidation 5,212, Home Improvement 3,605.
- **Employment:** Full-time 19,473, Part-time 6,510, Self-employed 4,926, Unemployed 1,672.

## 4. Issues found and rules applied

The rules are assumptions. Each one is a single line in `sql/01_staging.sql` and can be changed if the business disagrees. No rows are deleted: every issue is flagged, and only clearly impossible values are set to NULL.

| # | Issue | Rows | Rule applied | Flag column |
|---|---|---|---|---|
| R1 | Age over 100 (values 123 and 144) | 5 | Age set to NULL, raw value kept in `person_age_raw` | flag_age_invalid |
| R2 | Employment length over 60 years, or greater than age minus 14 (max value 123) | 2 | Set to NULL, raw value kept in `emp_length_raw` | flag_emp_length_invalid |
| R3 | Employment length blank | 895 (2.7%) | Kept NULL | flag_emp_length_missing |
| R4 | Income over 1,000,000 (max 6,000,000) | 9 | Kept, flagged as outlier. Exclude these rows from averages if they distort a visual | flag_income_outlier |
| R5 | Interest rate blank | 3,116 (9.6%) | Kept NULL in SQL. Imputation by loan grade happens later in Python and is documented there | flag_int_rate_missing |
| R6 | Employment type "Unemployed" but employment length above 0 | 1,421 | Kept. Tenure is read as previous employment | flag_unemployed_with_tenure |
| R7 | `loan_percent_income` differs from loan amount / income by more than rounding | 338 | `loan_to_income_ratio` is used as the trusted ratio (it matches amount / income on every row). `loan_percent_income` is kept for reference only | flag_lpi_rounding_mismatch |
| R8 | `other_debt`, `debt_to_income_ratio` and `credit_utilization_ratio` are unique on every row; the dictionary calls other_debt "simulated" | all | Kept, and labelled as simulated in the report and README | none |
| R9 | State "BC" is an abbreviation while the other states are full names | 3,679 | Relabelled to "British Columbia" | none |
| R10 | Category labels in upper case (RENT, DEBTCONSOLIDATION) | all | Relabelled to title case (Rent, Debt Consolidation) | none |

**Summary columns:**
- `dq_flag_count` counts the flags raised on a row.
- `dq_flag` is 0 for a clean row and 1 if any flag is raised.

**Result:**
- 27,043 rows are clean (83.0%).
- 5,538 rows have at least one flag.

Most of those flags are the missing interest rate (R5) and the unemployed tenure (R6), which do not stop a row from being used.

**Data type checks:**
- 0 values failed to convert to their data type across all 18 typed columns.
- 0 category labels are unmapped.

## 5. What the data cannot answer

- **No dates.** There is no application, origination or default date, so trends over time, vintage analysis and time to default are not possible. This is why the model has no date dimension.
- **No loan performance history.** There are no payments, arrears stages or recovery amounts, so loss given default and exposure at default cannot be measured. "Defaulted loan amount" is the original loan amount of defaulted loans, not the actual loss.
- **No rejected applications.** Every row is a granted loan, so approval rates and reject inference are out of scope. "Approval policy" analysis can only show what happens if the bank stops lending to a segment that it currently lends to.
- **Simulated debt fields.** Conclusions based on `other_debt`, `debt_to_income_ratio` and `credit_utilization_ratio` must be labelled as based on simulated data.
- **Fair lending caution.** Gender and marital status are in the data. They can be used to TEST fairness (do outcomes differ by group?), but must not be recommended as lending criteria.
- **Small segments.** Grade G has 64 loans, grade F has 241, and home ownership "Other" has 107. Rates for these are shown with their counts and treated as indicative.

## 6. Model built from the audit

| View | Rows | Purpose |
|---|---|---|
| `p01.stg_loans` | 32,581 | Typed, cleaned, flagged, with reporting bands |
| `p01.fact_loan` | 32,581 | One row per loan: amounts, rates, ratios, default flag, keys |
| `p01.dim_borrower` | 32,581 | One row per client: age band, gender, marital status, education, home ownership, employment, income band, prior default, credit history band |
| `p01.dim_geography` | 18 | Country, state, city, coordinates |
| `p01.dim_loan_product` | 166 | Intent x grade x term combinations that exist, with grade sort and grade tier |

**Reporting bands:**
- Age: 20-24, 25-29, 30-34, 35-44, 45-54, 55+.
- Income: under 25K up to 150K+.
- Loan amount: under 5K up to 20K+.
- Interest rate: under 8% up to 17%+, plus Missing.
- Loan-to-income: under 10% up to 40%+.
- Debt-to-income: under 20% up to 80%+.
- Credit history: 2-4, 5-9, 10-14 and 15+ years.

## 7. Validation results

| Check | Raw (SQL) | Staging | Fact | Python (xlsx) | Result |
|---|---|---|---|---|---|
| Row count | 32,581 | 32,581 | 32,581 | 32,581 | PASS |
| Default rate | 21.82% | | 21.82% | 21.82% | PASS |
| Total loan amount | 312,431,300 | 312,431,300 | 312,431,300 | 312,431,300 | PASS |
| Defaults | | | 7,108 | 7,108 | PASS |
| Defaulted loan amount | | | 77,125,375 | 77,125,375 | PASS |
| Orphan keys (3 dimensions) | | | 0 | | PASS |
| Duplicate keys (3 dimensions and fact) | | | 0 | | PASS |
| Cast failures | | 0 | | | PASS |

## 8. Business questions from the brief (to answer in the report)

1. Which types of borrowers are more likely to default?
2. Do certain loan purposes carry more risk?
3. How do loan-to-income and debt-to-income ratios relate to repayment?
4. Does employment type or home ownership make a difference?
5. How do past defaults or longer credit histories affect outcomes?
6. Are there clear differences between the USA, UK and Canada?
7. Which loan grades or terms are safer, and which are riskier?
8. Can borrowers be grouped into "safe" and "risky" segments?
