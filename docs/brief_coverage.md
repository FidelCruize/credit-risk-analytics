# Brief coverage: every business question, where it is answered

The brief is in `docs/source/Credit Risk Analytics Challenge Brief.docx`. Below, each question is matched with the page and visual that answers it. Each answer is one line with the number behind it, for the whole book (32,581 loans, default rate 21.8%). Every visual updates with the Country, Loan grade and Loan intent slicers.

| # | Brief question | Page and visual | Answer (whole book) |
|---|---|---|---|
| 1 | Which types of borrowers are more likely to default? | Key Influencers: Key influencers + Top segments. Executive Overview: grade, intent and home ownership charts | Grade G is the strongest single signal (4.61x more likely to default). Next come a loan worth 40%+ of income, high debt-to-income, and renting. |
| 2 | Do certain loan purposes carry more risk? | Executive Overview: Default rate by loan intent | Yes. Debt consolidation 28.6%, medical 26.7% and home improvement 26.1% are above the 21.8% average. Venture 14.8% and education 17.2% are below it. |
| 3 | How do loan-to-income and debt-to-income relate to repayment? | Risk Drivers: Loan-to-income and Debt-to-income charts | Strongly. Loan-to-income under 10% defaults at 11.5%, while 40%+ defaults at 74.6%. Debt-to-income goes from 11.1% (under 20%) to 74.3% (80%+). The source says "other debt" is simulated, so treat debt-to-income with care. |
| 4 | Does employment type or home ownership make a difference? | Executive Overview: home ownership. Risk Drivers: Employment type | Home ownership does: renters default at 31.6%, owners at 7.5%, mortgage holders at 12.6%. Employment type barely does: 21.6% (full-time) to 22.7% (unemployed). |
| 5 | How do past defaults or longer credit histories affect outcomes? | Risk Drivers: Prior default on file and Credit history length | A prior default doubles the risk: 37.8% vs 18.4%. Credit history length hardly matters: 20.3% to 22.7% across the bands. |
| 6 | Are there clear differences between the USA, UK and Canada? | Risk Drivers: By country (the title states the gap) | No. Canada 21.9%, UK 21.7% and USA 21.9%. The gap is under half a point, so country is not a useful risk signal. |
| 7 | Which loan grades or terms are safer, and which are riskier? | Executive Overview: grade chart (Rate / Loans / Amount toggle). Risk Drivers: Loan term | Grades A to C are safe (10.0% to 20.7%). The cliff is C to D: D is 59.0%, rising to 98.4% for G. Terms differ only a little: 12 months 19.9%, 60 months 22.3%. |
| 8 | Can groups of borrowers be identified that look safe versus risky? | Approval Policy: Model check (deciles). Key Influencers: Top segments | Yes. The model's safest 10% (D01) default at 1%, the riskiest 10% (D10) at 84%. The Top segments tab lists the riskiest borrower profiles. |
| + | Suggest safer and fairer lending policies | Approval Policy: cut-off slider, KPIs, grade table, "What changes at this cut-off" | A 50% PD cut-off approves 84.6% of loans and avoids 3,729 defaults (52% of all defaults). It still lends $253M (81% of the money), and the approved book defaults at 12.3% instead of 21.8%. The cost is 1,274 good loans declined (5.0% of repaid loans). |
| + | Spot early signs of financial trouble | Risk Drivers: loan-to-income, debt-to-income, prior default | The early warning signs are a loan above 30% of income, debt above 60% of income, and a default on file. Past delinquencies are in the data but not charted yet. That is the one open gap. |

**Honest notes**
- The country gap is negligible. The dashboard title says so ("country barely matters") rather than inventing a difference.
- Defaulted amount is the original loan amount. It is not the final loss, because the data has no recoveries.
- All money is in USD, as the source Data Dictionary states. This includes the UK and Canada loans.
