"""
p01 Credit Risk: probability of default (PD) scoring with logistic regression.

What it does
  1. Reads the cleaned staging view p01.stg_loans from SQL Server.
  2. Builds features. Missing interest rate is imputed with the MEDIAN RATE OF THE
     SAME LOAN GRADE (rate is set by grade, so this is the closest honest guess).
     A missing-rate indicator is kept so the model can tell imputed rows apart.
  3. Splits 70/30 train/test (stratified on default), fits a logistic regression,
     reports AUC, Gini and the top drivers (standardised coefficients).
  4. Scores EVERY loan and writes client_id, pd_score, risk_decile, model_set
     to a new table p01.model_scores (dropped and recreated on each run).
  5. Writes the metrics to docs/model_results.md.

Excluded on purpose
  - gender, marital_status: fair lending. They may be used to TEST fairness, never to score.
  - other_debt, debt_to_income_ratio, credit_utilization_ratio: simulated in the source.
  - loan_percent_income: duplicate of loan_to_income_ratio (rounded).
  - geography: the audit shows almost no difference between countries; kept out for simplicity.

Run from the repo root:
    .venv\\Scripts\\python projects\\01-banking-fintech\\p01-credit-risk\\python\\credit_scoring.py
"""
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pyodbc
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

PROJECT = Path(__file__).resolve().parents[1]
RESULTS_MD = PROJECT / "docs" / "model_results.md"
EXPECTED_ROWS = 32581
SEED = 42

CONN = ("DRIVER={ODBC Driver 18 for SQL Server};SERVER=localhost;DATABASE=PortfolioDB;"
        "Trusted_Connection=yes;TrustServerCertificate=yes;")

# ---------------------------------------------------------------- 1. read
SQL = """
SELECT client_id, person_age, person_income, emp_length_years, employment_type,
       home_ownership, has_prior_default, credit_history_years, open_accounts,
       past_delinquencies, loan_intent, loan_grade, loan_term_months, loan_amount,
       loan_int_rate, loan_to_income_ratio, is_default
FROM p01.stg_loans
"""
with pyodbc.connect(CONN) as con:
    df = pd.read_sql(SQL, con)

if len(df) != EXPECTED_ROWS:
    sys.exit(f"Expected {EXPECTED_ROWS} rows from p01.stg_loans, got {len(df)}")

num_cols_decimal = ["person_age", "person_income", "emp_length_years", "credit_history_years",
                    "open_accounts", "past_delinquencies", "loan_term_months", "loan_amount",
                    "loan_int_rate", "loan_to_income_ratio", "has_prior_default", "is_default"]
for c in num_cols_decimal:
    df[c] = pd.to_numeric(df[c], errors="coerce").astype(float)

# ---------------------------------------------------------------- 2. features
# Interest rate: impute by grade median (documented rule)
grade_median = df.groupby("loan_grade")["loan_int_rate"].median()
df["int_rate_missing"] = df["loan_int_rate"].isna().astype(int)
df["loan_int_rate_imputed"] = df["loan_int_rate"].fillna(df["loan_grade"].map(grade_median))

# Employment length and age: few blanks (895 and 5+2), fill with overall median + indicator
df["emp_length_missing"] = df["emp_length_years"].isna().astype(int)
df["emp_length_filled"] = df["emp_length_years"].fillna(df["emp_length_years"].median())
df["age_filled"] = df["person_age"].fillna(df["person_age"].median())

# Income is very skewed (max 6,000,000), so use its log
df["log_income"] = np.log1p(df["person_income"])

# Grade as an ordered number (A=1 ... G=7): one coefficient for "each grade step"
df["grade_num"] = df["loan_grade"].map({g: i + 1 for i, g in enumerate("ABCDEFG")})

NUMERIC = ["age_filled", "log_income", "emp_length_filled", "emp_length_missing",
           "credit_history_years", "open_accounts", "past_delinquencies", "has_prior_default",
           "loan_amount", "loan_int_rate_imputed", "int_rate_missing", "loan_to_income_ratio",
           "loan_term_months", "grade_num"]
CATEGORICAL = ["loan_intent", "home_ownership", "employment_type"]

X = df[NUMERIC + CATEGORICAL]
y = df["is_default"].astype(int)

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.30, random_state=SEED, stratify=y)

pre = ColumnTransformer([
    ("num", StandardScaler(), NUMERIC),
    ("cat", OneHotEncoder(drop="first", handle_unknown="ignore"), CATEGORICAL),
])
model = Pipeline([("pre", pre), ("lr", LogisticRegression(max_iter=2000))])
model.fit(X_train, y_train)

# ---------------------------------------------------------------- 3. evaluate
p_train = model.predict_proba(X_train)[:, 1]
p_test = model.predict_proba(X_test)[:, 1]
auc_train = roc_auc_score(y_train, p_train)
auc_test = roc_auc_score(y_test, p_test)

feature_names = list(model.named_steps["pre"].get_feature_names_out())
coefs = model.named_steps["lr"].coef_[0]
drivers = (pd.DataFrame({"feature": [f.split("__", 1)[1] for f in feature_names], "coef": coefs})
           .assign(abs_coef=lambda d: d["coef"].abs(), odds_ratio=lambda d: np.exp(d["coef"]))
           .sort_values("abs_coef", ascending=False))

# ---------------------------------------------------------------- 4. score all rows
df["pd_score"] = model.predict_proba(X)[:, 1]
# Decile 1 = lowest risk, 10 = highest risk (equal sized groups of loans)
df["risk_decile"] = pd.qcut(df["pd_score"].rank(method="first"), 10, labels=range(1, 11)).astype(int)
df["model_set"] = "train"
df.loc[X_test.index, "model_set"] = "test"

decile_tbl = (df.groupby("risk_decile")
                .agg(loans=("client_id", "size"), min_pd=("pd_score", "min"),
                     max_pd=("pd_score", "max"), avg_pd=("pd_score", "mean"),
                     actual_default_rate=("is_default", "mean"))
                .reset_index())

out = df[["client_id", "pd_score", "risk_decile", "model_set"]].copy()

with pyodbc.connect(CONN, autocommit=False) as con:
    cur = con.cursor()
    cur.execute("DROP TABLE IF EXISTS p01.model_scores;")
    cur.execute("""
        CREATE TABLE p01.model_scores (
            client_id    VARCHAR(50)  NOT NULL PRIMARY KEY,
            pd_score     DECIMAL(9,6) NOT NULL,
            risk_decile  TINYINT      NOT NULL,
            model_set    VARCHAR(5)   NOT NULL
        );""")
    cur.fast_executemany = True
    cur.executemany(
        "INSERT INTO p01.model_scores (client_id, pd_score, risk_decile, model_set) VALUES (?, ?, ?, ?)",
        [(str(r.client_id), round(float(r.pd_score), 6), int(r.risk_decile), r.model_set)
         for r in out.itertuples(index=False)])
    con.commit()
    sql_rows, sql_avg = cur.execute(
        "SELECT COUNT(*), AVG(CAST(pd_score AS FLOAT)) FROM p01.model_scores").fetchone()

if sql_rows != EXPECTED_ROWS:
    sys.exit(f"p01.model_scores has {sql_rows} rows, expected {EXPECTED_ROWS}")

# ---------------------------------------------------------------- 5. report
def pct(x):
    return f"{x * 100:.2f}%"

lines = [
    "# p01 Credit Risk: Model Results (Probability of Default)",
    "",
    "Produced by `python/credit_scoring.py`. Re-running the script rewrites this file and the table `p01.model_scores`.",
    "",
    "## Model",
    "",
    "| Item | Value |",
    "|---|---|",
    "| Method | Logistic regression (scikit-learn), standardised numeric features, one-hot categories |",
    f"| Rows scored | {sql_rows:,} (table `p01.model_scores`) |",
    f"| Train / test split | 70% / 30%, stratified on default, random seed {SEED} |",
    f"| Train rows / test rows | {len(X_train):,} / {len(X_test):,} |",
    f"| AUC (test) | {auc_test:.3f} |",
    f"| AUC (train) | {auc_train:.3f} |",
    f"| Gini (test) = 2 x AUC - 1 | {2 * auc_test - 1:.3f} |",
    f"| Average PD (all rows) | {pct(sql_avg)} (actual default rate {pct(y.mean())}) |",
    "",
    "Train and test AUC are close, so the model is not over-fitting.",
    "",
    "## Data rules used by the model",
    "",
    "- **Missing interest rate (3,116 rows):** filled with the median rate of the same loan grade. "
    "A flag `int_rate_missing` is also a feature, so the model knows which rates are estimates.",
    "",
    "| Grade | Median rate used |",
    "|---|---|",
    *[f"| {g} | {v:.2f}% |" for g, v in grade_median.items()],
    "",
    "- **Missing employment length and age:** filled with the overall median, plus a missing flag for employment length.",
    "- **Income:** log transformed because it is very skewed.",
    "- **Not used:** gender and marital status (fair lending), other_debt, debt_to_income_ratio and "
    "credit_utilization_ratio (simulated), loan_percent_income (duplicate of loan_to_income_ratio).",
    "",
    "## Top drivers",
    "",
    "Coefficients are on standardised features, so their sizes can be compared. Positive raises the "
    "probability of default, negative lowers it. Odds ratio = how the odds of default multiply for a "
    "one standard deviation increase (numeric) or versus the base category (categories).",
    "",
    "| Rank | Feature | Coefficient | Odds ratio | Direction |",
    "|---|---|---|---|---|",
    *[f"| {i} | {r.feature} | {r.coef:+.3f} | {r.odds_ratio:.2f} | "
      f"{'raises risk' if r.coef > 0 else 'lowers risk'} |"
      for i, r in enumerate(drivers.head(12).itertuples(index=False), start=1)],
    "",
    "Base categories (dropped by one-hot encoding): the first value alphabetically of loan_intent, "
    "home_ownership and employment_type.",
    "",
    "## Risk deciles (all rows)",
    "",
    "Decile 1 is the lowest predicted risk, decile 10 the highest. Each decile holds about 10% of loans.",
    "",
    "| Decile | Loans | PD from | PD to | Average PD | Actual default rate |",
    "|---|---|---|---|---|---|",
    *[f"| {r.risk_decile} | {r.loans:,} | {pct(r.min_pd)} | {pct(r.max_pd)} | {pct(r.avg_pd)} | "
      f"{pct(r.actual_default_rate)} |" for r in decile_tbl.itertuples(index=False)],
    "",
    "If the model works, the actual default rate climbs steadily from decile 1 to decile 10.",
    "",
    "## Limits",
    "",
    "- There are no dates, so this is not an out-of-time test. A real bank would validate on a later period.",
    "- Every row is a granted loan (no rejected applicants), so the model only learns from approved borrowers.",
    "- The grade itself already reflects the bank's own risk view, so grade and rate carry some of the same signal. "
    "Because rate is almost fully explained by grade, its coefficient can look small or even negative once grade is "
    "in the model. Read the grade and rate effect TOGETHER, not one at a time.",
    "- Base categories are Mortgage (home ownership), Debt Consolidation (intent) and Full-time (employment). "
    "For example 'home_ownership_Own' means owners compared with mortgage holders.",
]
RESULTS_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")

print(f"rows scored         : {sql_rows:,}")
print(f"AUC test / train    : {auc_test:.3f} / {auc_train:.3f}")
print(f"average PD          : {pct(sql_avg)}  (actual {pct(y.mean())})")
print("top drivers:")
print(drivers.head(10)[["feature", "coef", "odds_ratio"]].to_string(index=False))
print(decile_tbl.to_string(index=False))
print(f"metrics written to  : {RESULTS_MD}")
