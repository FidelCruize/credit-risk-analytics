# Data

| Item | Value |
|---|---|
| Source | Onyx Data, **DataDNA Dataset Challenge, September 2025: Credit Risk Analytics** (https://datadna.onyxdata.co.uk) |
| File | [`raw/DataDNA-Dataset-Challenge-Credit-Risk-Analytics-Dataset-September-2025/Credit_Risk_Dataset_Onyx_Data_September_25.xlsx`](raw/DataDNA-Dataset-Challenge-Credit-Risk-Analytics-Dataset-September-2025/Credit_Risk_Dataset_Onyx_Data_September_25.xlsx) (6.4 MB) |
| Sheets | `Credit Risk Data`: 32,581 rows x 29 columns, one row per loan (one loan per client). `Data Dictionary`: 29 rows |
| Currency | USD for all amounts, including loans in the UK and Canada (as the data dictionary states) |
| Target | `loan_status`: 1 = default, 0 = non-default. Default rate 21.82% |
| Context | Fictional "Nova Bank", lending in the USA, UK and Canada. The challenge brief is in [`../docs/source/`](../docs/source) |

Credit: the dataset was created by Onyx Data for the DataDNA community challenge and is shared here for portfolio and learning use. All credit for the data goes to Onyx Data.

## Data dictionary

| Column | Description |
|---|---|
| client_ID | Unique identifier for each client |
| person_age | Age of the applicant (years) |
| person_income | Annual income of the applicant (USD) |
| person_home_ownership | Home ownership status (RENT / OWN / MORTGAGE / OTHER) |
| person_emp_length | Employment length (years) |
| loan_intent | Purpose of the loan (PERSONAL, MEDICAL, EDUCATION, VENTURE, DEBTCONSOLIDATION, HOMEIMPROVEMENT) |
| loan_grade | Credit grade assigned to the loan (A to G) |
| loan_amnt | Requested loan amount (USD) |
| loan_int_rate | Loan interest rate (%) |
| loan_status | Loan repayment status (0 = non-default, 1 = default) |
| loan_percent_income | Percentage of income allocated to loan repayment |
| cb_person_default_on_file | Whether the applicant has defaulted before (Y / N) |
| cb_person_cred_hist_length | Length of credit history (years) |
| gender | Gender of the applicant (Male / Female) |
| marital_status | Marital status (Single / Married / Divorced / Widowed) |
| education_level | Education level (High School / Bachelor / Master / PhD) |
| country | Country of residence (USA, UK, Canada) |
| state | State or province of residence (9) |
| city | City of residence (18) |
| city_latitude | Latitude of the city |
| city_longitude | Longitude of the city |
| employment_type | Employment type (Full-time / Part-time / Self-employed / Unemployed) |
| loan_term_months | Loan term in months (12, 24, 36, 60) |
| loan_to_income_ratio | Loan amount divided by applicant income |
| other_debt | **Simulated** additional debt held by the applicant (USD) |
| debt_to_income_ratio | Total debt obligations divided by applicant income (uses the simulated debt) |
| open_accounts | Number of open credit accounts |
| credit_utilization_ratio | Credit utilisation ratio (0 to 1) |
| past_delinquencies | Number of past delinquencies or late payments |

## Known issues

These are found and handled in SQL. The full detail is in [`../docs/data_audit.md`](../docs/data_audit.md).

| Issue | Rows | Handling |
|---|---|---|
| Age over 100 (123, 144) | 5 | Set to NULL, flagged |
| Impossible employment length | 2 | Set to NULL, flagged |
| Employment length blank | 895 | Kept NULL, flagged |
| Income over 1M | 9 | Kept, flagged as outliers |
| Interest rate blank | 3,116 | Kept NULL in SQL, filled by grade median in the Python model, flagged |
| "Unemployed" with tenure | 1,421 | Kept (read as previous job), flagged |
| `loan_percent_income` rounding mismatch | 338 | `loan_to_income_ratio` used instead, flagged |
| Simulated debt fields | all | Labelled as simulated wherever they are used |

The data has no dates, no payment history and no rejected applications. So there is no trend analysis, no measured loss (the defaulted amount is the original loan amount), and no reject inference.
