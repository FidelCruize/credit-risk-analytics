# p01 Credit Risk (Nova Bank)

**Result:** a 50% predicted-default cut-off would approve 84.6% of loans and avoid 3,729 defaults (52% of all defaults). It cuts the approved book's default rate from 21.8% to 12.3%, while still lending $253M (81% of the money).

![Executive Overview](docs/screenshots_preview/01_overview.jpg)

## Business question
Nova Bank lends personal, medical, education and business loans in the USA, UK and Canada. It wants to lend fairly and still avoid unnecessary risk. Approving too many high-risk loans loses money. Being too strict loses good customers.

The challenge brief (Onyx Data DataDNA, September 2025) asks:
1. Which types of borrowers are more likely to default?
2. Do certain loan purposes carry more risk?
3. How do loan-to-income and debt-to-income relate to repayment?
4. Does employment type or home ownership make a difference?
5. How do past defaults or longer credit histories affect outcomes?
6. Are there clear differences between the USA, UK and Canada?
7. Which loan grades or terms are safer, and which are riskier?
8. Can safe and risky groups of borrowers be identified?

Each question is answered, with its number, in [docs/brief_coverage.md](docs/brief_coverage.md).

## Data and audit
- **Source:** Onyx Data DataDNA Challenge, September 2025. One sheet with 32,581 loans and 29 columns, plus a data dictionary. All money is in **USD**, as the dictionary states.
- **Not committed:** the raw file stays local; download it from the challenge page.
- **Audit:** I found 10 issues, and the rules applied to each are in [docs/data_audit.md](docs/data_audit.md). Examples:
  - ages of 123 and 144 are set to null;
  - 3,116 missing interest rates are flagged;
  - the "simulated" debt fields are labelled as simulated;
  - BC is relabelled to British Columbia.
- **Limits:** the data has no dates, no payment history and no rejected applications. So "defaulted amount" is the original loan amount, not the final loss.

## Approach
| Step | Tool | Output |
|---|---|---|
| Load | Python (`scripts/load_to_sql.py`) | Raw tables in SQL Server `PortfolioDB`, schema `p01` |
| Clean and model | SQL (`sql/01_staging.sql`, `02_star_schema.sql`) | Staging view with data-quality flags; star schema with `fact_loan` and 3 dimensions |
| Validate | SQL + Python (`sql/03_validation.sql`, `python/validate_totals.py`) | Row count, default rate, totals: SQL = Power BI = Excel source |
| Predict | Python (`python/credit_scoring.py`) | Logistic regression probability of default (PD) for every loan, `p01.model_scores` |
| Report | Power BI, saved as PBIP (`powerbi/`) | 4 menu pages, 1 drill-through page, 1 tooltip page, plus a phone layout |

**Model:** logistic regression, stratified 70/30 split. Test AUC is 0.874 (train 0.869, so it does not over-fit), and the Gini is 0.747. The average PD is 21.87%, against an actual default rate of 21.82%. Gender and marital status are left out for fair lending. Details are in [docs/model_results.md](docs/model_results.md).

**DAX and what-if:**
- A what-if parameter, `Approval Cut-off`, drives the approval measures: Approval Rate, Default Rate of Approved, Defaults Avoided, Volume Lost and Good Loans Declined.
- Status measures colour the KPI values and the SVG icons green, amber or red.
- Context measures give each KPI a comparison ("-9.6 pts vs book 21.8%").
- A Rate / Loans / Amount toggle uses a disconnected table and a dynamic format string.
- The walkthrough is in [docs/POWERBI_LEARNING_GUIDE.md](docs/POWERBI_LEARNING_GUIDE.md).

## Key findings
1. **Grade is the strongest signal.** Grades A to C default at 10.0% to 20.7%. The cliff is C to D: grade D defaults at 59.0%, rising to 98.4% for G.
2. **Loan size relative to income matters a lot.** Loans worth under 10% of income default at 11.5%; loans worth 40%+ default at 74.6%.
3. **Renters default far more:** 31.6%, against 12.6% with a mortgage and 7.5% for owners.
4. **A prior default doubles the risk:** 37.8% vs 18.4%.
5. **Loan purpose:** debt consolidation (28.6%), medical (26.7%) and home improvement (26.1%) are riskiest; venture (14.8%) and education (17.2%) are safest.
6. **Country, employment type, credit history length and loan term barely matter.** Country is 21.7% to 21.9%, and employment type is 21.6% to 22.7%.
7. **The model separates risk well.** Its safest 10% of borrowers default at 1%, its riskiest 10% at 84%.

## Recommendations
1. **Use a PD cut-off of about 50% for new loans.** It approves 84.6% and avoids 52% of defaults. The cost is 1,274 good loans declined (5% of repaid loans).
2. **Price or cap grades D to G.** That is where default jumps from 21% to 59%+. Ask for a lower loan-to-income or collateral there.
3. **Cap loan-to-income at around 30%,** where the default rate passes the book average.
4. **Do not use country, gender or marital status as lending criteria.** Country adds no signal, and the other two are fair-lending risks.
5. **Collect dates, payments and recoveries,** so the bank can measure real losses and not just defaulted amounts.

## Screenshots
| Page | Image |
|---|---|
| Executive Overview | [01_overview.jpg](docs/screenshots_preview/01_overview.jpg) |
| Risk Drivers | [02_risk_drivers.jpg](docs/screenshots_preview/02_risk_drivers.jpg) |
| Key Influencers | [03_key_influencers.jpg](docs/screenshots_preview/03_key_influencers.jpg) |
| Approval Policy | [04_approval_policy.jpg](docs/screenshots_preview/04_approval_policy.jpg) |
| Borrower Detail (drill-through) | [05_borrower_detail.jpg](docs/screenshots_preview/05_borrower_detail.jpg) |
| Phone layout | [06_phone_kpis.jpg](docs/screenshots_preview/06_phone_kpis.jpg), [07_phone_menu.jpg](docs/screenshots_preview/07_phone_menu.jpg) |

## Setup and how to run
Needs Windows with SQL Server (Developer or Express) on `localhost`, ODBC Driver 18, Python 3.11+ and Power BI Desktop.

1. `python -m venv .venv` then `.venv\Scripts\pip install -r requirements.txt`
2. Download the dataset zip from the Onyx Data DataDNA September 2025 challenge (Credit Risk Analytics) into `data/raw/`. It is not included here.
3. In SSMS run `sql/00_setup.sql` once (creates `PortfolioDB`, schema `p01`, load log).
4. `.venv\Scripts\python python\load_to_sql.py` loads the raw sheets into `p01`.
5. Run `sql/01_staging.sql`, `sql/02_star_schema.sql`, then `sql/03_validation.sql` (all checks should PASS).
6. `.venv\Scripts\python python\credit_scoring.py` writes the PD scores to `p01.model_scores`.
7. Open `powerbi/p01_credit_risk.pbip` in Power BI Desktop and click Refresh. It connects to `localhost`, `PortfolioDB`.
8. Optional: `python\build_report.py` rebuilds the report pages from code (close Desktop first).

## Repo layout
```
data/raw/        dataset goes here (not committed)
sql/             00_setup, staging, star schema, validation
python/          loader, PD model, validation, report and model build scripts
powerbi/         PBIP: p01_credit_risk.Report (PBIR) and .SemanticModel (TMDL)
docs/            data audit, model results, brief coverage, Power BI guide, screenshots
```
