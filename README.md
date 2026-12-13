# Credit Risk Analytics: Nova Bank

**Result:** a 50% predicted-default cut-off approves 84.6% of loans and avoids 3,729 defaults (52% of all defaults). It cuts the approved book's default rate from **21.8% to 12.3%** and still lends $253M of the $312M (81%).

**Built with:** SQL Server (staging + star schema), Python (logistic regression PD model, test AUC 0.874), Power BI (PBIP, 87 DAX measures, what-if parameter, phone layout).

### [View the live interactive report](https://app.powerbi.com/view?r=eyJrIjoiYzI5ZjY1NzgtMGVkOS00NmNlLThmNTEtZWRmZTZkYzJmZjY2IiwidCI6ImY0MzFkYTgxLWIyYmQtNGRiNC1iNjk3LTNhOTUzYzA5MDk0NSJ9)

Click the screenshot to open the live report in your browser (no sign-in needed).

[![Executive Overview: click to open the live report](docs/images/01_executive_overview.jpg)](https://app.powerbi.com/view?r=eyJrIjoiYzI5ZjY1NzgtMGVkOS00NmNlLThmNTEtZWRmZTZkYzJmZjY2IiwidCI6ImY0MzFkYTgxLWIyYmQtNGRiNC1iNjk3LTNhOTUzYzA5MDk0NSJ9)

| Get it | Where |
|---|---|
| Live report | [View the live interactive report](https://app.powerbi.com/view?r=eyJrIjoiYzI5ZjY1NzgtMGVkOS00NmNlLThmNTEtZWRmZTZkYzJmZjY2IiwidCI6ImY0MzFkYTgxLWIyYmQtNGRiNC1iNjk3LTNhOTUzYzA5MDk0NSJ9) (Power BI, publish to web) |
| Power BI file | [`powerbi/p01_credit_risk.pbix`](powerbi/p01_credit_risk.pbix): download and open in Power BI Desktop (free). The data is imported, so it works offline |
| Power BI source (readable, diff-able) | [`powerbi/p01_credit_risk.Report`](powerbi/p01_credit_risk.Report) (PBIR) and [`powerbi/p01_credit_risk.SemanticModel`](powerbi/p01_credit_risk.SemanticModel) (TMDL) |
| Data | [`data/`](data): the original Excel file plus a data dictionary |
| SQL | [`sql/`](sql) and the [SQL query guide](docs/SQL_QUERIES.md), with every query and its result |
| How it was built | [docs/HOW_IT_WAS_BUILT.md](docs/HOW_IT_WAS_BUILT.md) |

---

## 1. Business problem

Nova Bank lends personal, medical, education and business loans to customers in the **USA, UK and Canada**. Most borrowers repay, but **1 in 5 loans (21.8%) defaults**, and those loans account for **$77.1M of the $312.4M lent (24.7%)**.

The bank wants to lend fairly and keep growing, without taking unnecessary risk:
- approving too many high-risk loans loses money;
- being too strict turns away good customers.

The bank needs to know who defaults, why, and what a safer approval policy would cost and save.

*Source: Onyx Data DataDNA Challenge, September 2025 (Credit Risk Analytics). The brief is in [`docs/source/`](docs/source).*

## 2. Business questions

The challenge brief asks:

1. Which types of borrowers are more likely to default?
2. Do certain loan purposes carry more risk?
3. How do loan-to-income and debt-to-income relate to repayment?
4. Does employment type or home ownership make a difference?
5. How do past defaults or longer credit histories affect outcomes?
6. Are there clear differences between borrowers in the USA, UK and Canada?
7. Which loan grades or terms are safer, and which are riskier?
8. Can groups of borrowers be identified that look "safe" versus "risky"?

It also asks for early signs of trouble and for suggested lending policy changes.

## 3. Answers from the dashboard

Every number below is from the Power BI report for the whole book, and was checked in SQL ([SQL query guide](docs/SQL_QUERIES.md#6-business-questions-sql04_business_questionssql)).

### Q1. Which borrowers default more?
**Grade, loan size relative to income, and renting.**
- In the Key Influencers visual, grade G borrowers are **4.61x** more likely to default.
- Grades D to G default at **61.2%**, against **14.9%** for grades A to C.
- Renters default at **31.6%**, against **12.6%** for borrowers with a mortgage.
- The riskiest profile combines these: **a renter borrowing 30 to 40% of their income defaults about 90% of the time, even in grades A to C.**

![Key Influencers](docs/images/03_key_influencers.jpg)

### Q2. Do loan purposes carry different risk?
**Yes.**
- Riskiest: debt consolidation **28.6%**, medical **26.7%**, home improvement **26.1%**. All are above the 21.8% average.
- Safest: venture **14.8%**, education **17.2%**.
- *(Executive Overview, "Default rate by loan intent")*

### Q3. How do loan-to-income and debt-to-income relate to repayment?
**This is the strongest money signal.**
- **Loan-to-income:** loans under 10% of income default at **11.5%**. The rate jumps at 30% of income (**64.0%**) and reaches **74.6%** at 40%+.
- **Debt-to-income:** the same shape, from **11.1%** (under 20%) to **71.8%** (60 to 80%). The source marks the debt field as simulated, so treat this as indicative.
- *(Risk Drivers page)*

![Risk Drivers](docs/images/02_risk_drivers.jpg)

### Q4. Do employment type or home ownership matter?
- **Home ownership does.** Renters default at **31.6%**, mortgage holders at **12.6%** and owners at **7.5%**.
- **Employment type barely does:** from **21.6%** (full-time) to **22.7%** (unemployed), only a 1-point spread.

### Q5. Past defaults and credit history?
- **A default on file doubles the risk:** **37.8%** vs **18.4%**.
- **Credit history length hardly matters:** **20.3% to 22.7%** across all bands.

### Q6. USA vs UK vs Canada?
**No real difference.** Canada **21.9%**, UK **21.7%**, USA **21.9%**, with the same average interest rate (11.0%) and about a third of the volume each. The dashboard title says so directly ("country barely matters") rather than inventing a story.

### Q7. Which grades and terms are safer or riskier?
- **Grades A to C are safe** (**10.0%, 16.3%, 20.7%**).
- **The cliff is C to D:** D defaults at **59.0%**, E at **64.4%**, F at **70.5%** and G at **98.4%**.
- The interest rate only rises from 13.5% (C) to 15.4% (D), which does not price in a risk that triples.
- **Terms barely differ:** 12 months **19.9%** vs 60 months **22.3%**.

### Q8. Can safe and risky groups be identified?
**Yes, with the PD model.**
- The safest 10% of borrowers (decile 1) default at **1.4%**, and the riskiest 10% (decile 10) at **83.8%**.
- Predicted and actual rates match decile by decile (test AUC **0.874**).
- *(Approval Policy page, "Model check")*

### Early warning signs
In order of strength:
1. A loan above **30% of income**.
2. Debt above **60% of income**.
3. **Renting**.
4. A **default on file**.
5. **Grade D or worse**.

The Borrower Detail drill-through page lists the individual loans behind any segment.

## 4. Recommendations and estimated impact

The impact figures come from the Approval Policy what-if page at a 50% PD cut-off. Move the slider to see other cut-offs.

| # | Recommendation | Estimated impact |
|---|---|---|
| 1 | **Score every application and decline those with a predicted default above about 50%** | Approves 84.6% of applications. Avoids **3,729 defaults** (52.5% of all defaults) and **$45M** of defaulted lending. The approved book defaults at **12.3% instead of 21.8%**. Cost: 1,274 good loans declined (5% of repaid loans) and $59M less volume |
| 2 | **Re-price or cap grades D to G** | Default triples from C (20.7%) to D (59.0%), but the rate rises by under 2 points. These grades are 15% of loans and over 40% of defaults |
| 3 | **Cap loan-to-income at about 30%** for renters and grades C and below | Default jumps from 21.3% (20 to 30% of income) to 64.0% (30 to 40%) |
| 4 | **Treat a prior default as a hard review trigger** | 37.8% default vs 18.4% without one |
| 5 | **Do not use country, gender or marital status** as lending criteria | Country adds no signal (0.2-point gap). Gender and marital status are a fair-lending risk and were left out of the model |
| 6 | **Collect dates, repayments and recoveries** | So the bank can measure real losses, vintages and time to default, which this data cannot show |

![Approval Policy](docs/images/04_approval_policy.jpg)

## 5. Dashboard tour

The report has 4 menu pages, a drill-through page, a tooltip page and a phone layout. Only native Power BI visuals are used.

| Page | What it answers | Key features |
|---|---|---|
| **Executive Overview** | How big is the problem, and where is it? | 8 KPI tiles, each with a status icon and a "vs book" line. Grade chart with a Rate / Loans / Amount toggle. Intent and home-ownership charts |
| **Risk Drivers** | What drives default? | 8 small charts: loan-to-income, debt-to-income, prior default, income, employment, credit history, term, country. Bars above the average are red |
| **Key Influencers** | Which factors matter most? | Native AI visual testing 12 fields; Top segments tab |
| **Approval Policy** | What if we change the rule? | PD cut-off slider, 5 policy KPIs, model decile chart, grade table, "What changes at this cut-off" tiles |
| **Borrower Detail** (drill-through) | Which loans are behind a number? | Right-click any bar > Drill through |
| **Phone layout** | The same report on a phone | Stacked KPIs, full-width charts, menu at the bottom |

| | |
|---|---|
| ![Borrower Detail](docs/images/05_borrower_detail.jpg) | ![Phone](docs/images/06_phone_kpis.jpg) |

## 6. Data model

**Power BI model:** one fact table (`fact_loan`) and three dimensions (borrower, geography, loan product). The model scores table holds the predicted default probability for each loan. There are also two small disconnected tables: the what-if cut-off and the chart toggle. Relationships are one-to-many and filter in a single direction. All 87 measures sit in one `_Measures` table, organised in 9 display folders.

![Power BI model](docs/images/powerbi_model.jpg)

**SQL schema:** the raw table is loaded as text, then `stg_loans` cleans and flags it. Four star schema views are built on top of `stg_loans`.

![SQL schema](docs/images/sql_schema.png)

## 7. Tools and techniques

| Area | What was used |
|---|---|
| SQL Server | `TRY_CAST` typing, CTE pipeline (typed > flagged > cleaned), data-quality flags, CASE banding with sort keys, surrogate keys with `DENSE_RANK` / `ROW_NUMBER`, star schema views, reconciliation and orphan-key tests |
| Python | pandas + SQLAlchemy loader with a load log; scikit-learn logistic regression with stratified split, imputation by grade, one-hot encoding, AUC / Gini, decile calibration; total reconciliation against the Excel file |
| Power BI | PBIP / PBIR / TMDL source control. DAX: `CALCULATE`, `REMOVEFILTERS`, `SELECTEDVALUE`, `SWITCH`, dynamic format strings, SVG icon measures. What-if parameter, Key Influencers, drill-through, report-page tooltip, slicer-based toggles (no bookmarks), phone layout. Report built from code (`python/build_report.py`) |
| Documentation | Data audit, SQL query guide, model results, brief coverage, two step-by-step learning guides |

## 8. How it was built (short)

1. **Audit:** profiled every column and found 10 issues. Each issue got a written rule ([data_audit.md](docs/data_audit.md)).
2. **Load:** loaded the Excel file into SQL Server as text, with a load log.
3. **Clean:** `stg_loans` types the data, applies the rules, flags issues and adds reporting bands.
4. **Model:** built a star schema of 1 fact and 3 dimension views.
5. **Validate:** reconciled rows, default rate and totals across raw, staging, fact, Python and Power BI. All PASS.
6. **Predict:** trained a logistic regression PD model and wrote a score for every loan back to SQL ([model_results.md](docs/model_results.md)).
7. **Report:** built the Power BI model, the DAX measures, the what-if parameter and the app-style report with a phone layout.
8. **Answer:** checked every brief question in SQL and in the report ([brief_coverage.md](docs/brief_coverage.md)).

The full step-by-step write-up, with the reasons behind each decision, is in **[docs/HOW_IT_WAS_BUILT.md](docs/HOW_IT_WAS_BUILT.md)**.

## 9. Validation

| Check | SQL raw | SQL fact | Python (Excel) | Power BI | Result |
|---|---|---|---|---|---|
| Loans | 32,581 | 32,581 | 32,581 | 32,581 | PASS |
| Default rate | 21.82% | 21.82% | 21.82% | 21.82% | PASS |
| Total lent | $312,431,300 | $312,431,300 | $312,431,300 | $312.4M | PASS |
| Defaulted amount | | $77,125,375 | $77,125,375 | $77.1M | PASS |
| Orphan keys / duplicate keys / cast failures | | 0 | | | PASS |

## 10. Repo structure

```
data/
  README.md                source, credit, data dictionary, known issues
  raw/.../Credit_Risk_Dataset_Onyx_Data_September_25.xlsx
sql/
  00_setup.sql             database, schema, load log
  01_staging.sql           stg_loans: typing, cleaning rules, flags, bands
  02_star_schema.sql       fact_loan + 3 dimensions
  03_validation.sql        PASS / FAIL checks
  04_business_questions.sql  one query per brief question
python/
  load_to_sql.py           loads the Excel file into SQL Server
  credit_scoring.py        PD model, writes p01.model_scores and docs/model_results.md
  validate_totals.py       reconciles SQL with the Excel file
  build_semantic_model.py, add_*.py, build_report.py   build the Power BI model and report from code
  draw_sql_schema.py       draws docs/images/sql_schema.png
powerbi/
  p01_credit_risk.pbix     ready-to-open Power BI file
  p01_credit_risk.pbip     + .Report (PBIR) + .SemanticModel (TMDL): the source
docs/
  HOW_IT_WAS_BUILT.md      full methodology
  SQL_QUERIES.md           every query, what it does, its result
  data_audit.md  model_results.md  brief_coverage.md
  LEARNING_GUIDE.md        SQL and Python, step by step
  POWERBI_LEARNING_GUIDE.md  Power BI, step by step
  images/                  screenshots, model view, SQL schema
  source/                  challenge brief
```

## 11. How to run

**Just view it:** download `powerbi/p01_credit_risk.pbix` and open it in [Power BI Desktop](https://www.microsoft.com/power-bi/desktop) (free, Windows).

**Rebuild everything from the data** (Windows, SQL Server Developer or Express on `localhost`, ODBC Driver 18, Python 3.11+):
1. `python -m venv .venv` then `.venv\Scripts\pip install -r requirements.txt`
2. In SSMS, run `sql/00_setup.sql`.
3. `.venv\Scripts\python python\load_to_sql.py` loads `data/raw` into schema `p01`.
4. Run `sql/01_staging.sql`, `sql/02_star_schema.sql`, then `sql/03_validation.sql`. All checks should PASS.
5. `.venv\Scripts\python python\credit_scoring.py` writes the PD scores.
6. Open `powerbi/p01_credit_risk.pbip` in Power BI Desktop and click **Refresh**.
7. Optional: run `sql/04_business_questions.sql` to see every answer in SQL.

**Live report:** the report is published to the web and anyone can open it here: [View the live interactive report](https://app.powerbi.com/view?r=eyJrIjoiYzI5ZjY1NzgtMGVkOS00NmNlLThmNTEtZWRmZTZkYzJmZjY2IiwidCI6ImY0MzFkYTgxLWIyYmQtNGRiNC1iNjk3LTNhOTUzYzA5MDk0NSJ9). The `.pbix` in this repo is the offline version.

## 12. Credits

- Data and brief: **Onyx Data**, DataDNA Dataset Challenge, September 2025.
- Analysis, SQL, model and report: **Umukoro Fidel**.
