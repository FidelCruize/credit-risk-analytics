"""
p01 Credit Risk: independent validation of the SQL model.

Reads the ORIGINAL Excel file with pandas (no SQL involved), computes the
headline totals, then compares them with p01.fact_loan in SQL Server.

Run from the repo root:
    .venv\\Scripts\\python projects\\01-banking-fintech\\p01-credit-risk\\python\\validate_totals.py
"""
from pathlib import Path
import sys

import pandas as pd
import pyodbc

PROJECT = Path(__file__).resolve().parents[1]
XLSX = next(PROJECT.glob("data/raw/**/Credit_Risk_Dataset_Onyx_Data_September_25.xlsx"), None)
if XLSX is None:
    sys.exit("Source xlsx not found under data/raw. Run scripts/load_to_sql.py p01 first (it extracts the zip).")

CONN = ("DRIVER={ODBC Driver 18 for SQL Server};SERVER=localhost;DATABASE=PortfolioDB;"
        "Trusted_Connection=yes;TrustServerCertificate=yes;")

# 1. Python side: straight from the Excel file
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

# 2. SQL side: the finished model
with pyodbc.connect(CONN, readonly=True) as con:
    row = con.cursor().execute("""
        SELECT COUNT(*),
               SUM(CAST(is_default AS INT)),
               CAST(AVG(CAST(is_default AS DECIMAL(9,6))) * 100 AS DECIMAL(6,2)),
               SUM(loan_amount),
               SUM(defaulted_amount),
               COUNT(DISTINCT loan_id)
        FROM p01.fact_loan
    """).fetchone()

sql = dict(zip(py.keys(), [int(row[0]), int(row[1]), float(row[2]), float(row[3]), float(row[4]), int(row[5])]))

# 3. Compare
print(f"Source file : {XLSX.name} (sheet '{data_sheet}')")
print(f"{'check':<24}{'python (xlsx)':>18}{'sql (fact_loan)':>18}  result")
failed = 0
for k in py:
    ok = abs(py[k] - sql[k]) < 0.005
    failed += not ok
    print(f"{k:<24}{py[k]:>18,.2f}{sql[k]:>18,.2f}  {'PASS' if ok else 'FAIL'}")
print("-" * 66)
print("ALL CHECKS PASS" if failed == 0 else f"{failed} CHECK(S) FAILED")
sys.exit(1 if failed else 0)
