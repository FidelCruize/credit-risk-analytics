# p01 Credit Risk: Model Results (Probability of Default)

Produced by `python/credit_scoring.py`. Re-running the script rewrites this file and the table `p01.model_scores`.

## Model

| Item | Value |
|---|---|
| Method | Logistic regression (scikit-learn), standardised numeric features, one-hot categories |
| Rows scored | 32,581 (table `p01.model_scores`) |
| Train / test split | 70% / 30%, stratified on default, random seed 42 |
| Train rows / test rows | 22,806 / 9,775 |
| AUC (test) | 0.874 |
| AUC (train) | 0.869 |
| Gini (test) = 2 x AUC - 1 | 0.747 |
| Average PD (all rows) | 21.87% (actual default rate 21.82%) |

Train and test AUC are close, so the model is not over-fitting.

## Data rules used by the model

- **Missing interest rate (3,116 rows):** filled with the median rate of the same loan grade. A flag `int_rate_missing` is also a feature, so the model knows which rates are estimates.

| Grade | Median rate used |
|---|---|
| A | 7.49% |
| B | 10.99% |
| C | 13.48% |
| D | 15.31% |
| E | 16.82% |
| F | 18.54% |
| G | 20.16% |

- **Missing employment length and age:** filled with the overall median, plus a missing flag for employment length.
- **Income:** log transformed because it is very skewed.
- **Not used:** gender and marital status (fair lending), other_debt, debt_to_income_ratio and credit_utilization_ratio (simulated), loan_percent_income (duplicate of loan_to_income_ratio).

## Top drivers

Coefficients are on standardised features, so their sizes can be compared. Positive raises the probability of default, negative lowers it. Odds ratio = how the odds of default multiply for a one standard deviation increase (numeric) or versus the base category (categories).

| Rank | Feature | Coefficient | Odds ratio | Direction |
|---|---|---|---|---|
| 1 | home_ownership_Own | -1.649 | 0.19 | lowers risk |
| 2 | grade_num | +1.283 | 3.61 | raises risk |
| 3 | loan_intent_Venture | -1.017 | 0.36 | lowers risk |
| 4 | loan_to_income_ratio | +0.899 | 2.46 | raises risk |
| 5 | loan_intent_Education | -0.815 | 0.44 | lowers risk |
| 6 | home_ownership_Rent | +0.731 | 2.08 | raises risk |
| 7 | log_income | -0.575 | 0.56 | lowers risk |
| 8 | home_ownership_Other | +0.561 | 1.75 | raises risk |
| 9 | loan_intent_Personal | -0.556 | 0.57 | lowers risk |
| 10 | loan_int_rate_imputed | -0.267 | 0.77 | lowers risk |
| 11 | loan_intent_Medical | -0.194 | 0.82 | lowers risk |
| 12 | loan_intent_Home Improvement | +0.142 | 1.15 | raises risk |

Base categories (dropped by one-hot encoding): the first value alphabetically of loan_intent, home_ownership and employment_type.

## Risk deciles (all rows)

Decile 1 is the lowest predicted risk, decile 10 the highest. Each decile holds about 10% of loans.

| Decile | Loans | PD from | PD to | Average PD | Actual default rate |
|---|---|---|---|---|---|
| 1 | 3,259 | 0.01% | 1.34% | 0.76% | 1.44% |
| 2 | 3,258 | 1.34% | 2.63% | 1.95% | 2.58% |
| 3 | 3,258 | 2.63% | 4.42% | 3.47% | 4.88% |
| 4 | 3,258 | 4.42% | 6.97% | 5.61% | 6.54% |
| 5 | 3,258 | 6.97% | 10.72% | 8.71% | 8.50% |
| 6 | 3,258 | 10.73% | 16.46% | 13.34% | 10.53% |
| 7 | 3,258 | 16.46% | 25.79% | 20.64% | 18.57% |
| 8 | 3,258 | 25.79% | 40.36% | 32.69% | 29.01% |
| 9 | 3,258 | 40.37% | 63.88% | 51.17% | 52.36% |
| 10 | 3,258 | 63.88% | 99.96% | 80.35% | 83.76% |

If the model works, the actual default rate climbs steadily from decile 1 to decile 10.

## Limits

- There are no dates, so this is not an out-of-time test. A real bank would validate on a later period.
- Every row is a granted loan (no rejected applicants), so the model only learns from approved borrowers.
- The grade itself already reflects the bank's own risk view, so grade and rate carry some of the same signal. Because rate is almost fully explained by grade, its coefficient can look small or even negative once grade is in the model. Read the grade and rate effect TOGETHER, not one at a time.
- Base categories are Mortgage (home ownership), Debt Consolidation (intent) and Full-time (employment). For example 'home_ownership_Own' means owners compared with mortgage holders.
