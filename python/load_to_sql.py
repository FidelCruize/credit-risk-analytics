"""
Load the raw Credit Risk files into SQL Server (schema p01).

Usage (Windows CMD, from the repo root):
    python python\\load_to_sql.py
    python python\\load_to_sql.py --server "localhost" --database PortfolioDB

Run sql\\00_setup.sql once first (creates PortfolioDB, schema p01 and meta.load_log).

What it does:
    1. Uses data/raw/ in this repo
    2. Extracts any .zip files found there
    3. Loads every .csv, .txt and every sheet of every .xlsx/.xls into schema p01
       as raw_<file>[_<sheet>], all columns as text (typing happens in stg_ views)
    4. Adds _source_file and _loaded_at columns
    5. Verifies row counts in SQL and writes to meta.load_log
"""
import argparse
import re
import sys
import zipfile
from datetime import datetime
from pathlib import Path
from urllib.parse import quote_plus

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.types import NVARCHAR

REPO = Path(__file__).resolve().parents[1]


def snake(name: str) -> str:
    s = re.sub(r"[^0-9a-zA-Z]+", "_", str(name)).strip("_").lower()
    s = re.sub(r"_+", "_", s)
    if not s:
        s = "col"
    if s[0].isdigit():
        s = "c_" + s
    return s[:120]


def unique_cols(cols):
    seen, out = {}, []
    for c in cols:
        base = snake(c)
        n = seen.get(base, 0)
        out.append(base if n == 0 else f"{base}_{n}")
        seen[base] = n + 1
    return out


def find_raw_folder(code: str) -> Path:
    raw = REPO / "data" / "raw"
    if not raw.exists():
        sys.exit("No data/raw folder. Download the dataset zip into data/raw first.")
    return raw


def read_csv(path: Path) -> pd.DataFrame:
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return pd.read_csv(path, dtype=str, encoding=enc, sep=None, engine="python", keep_default_na=False)
        except UnicodeDecodeError:
            continue
    sys.exit(f"Could not decode {path.name}")


def collect_frames(raw: Path):
    for z in raw.rglob("*.zip"):
        target = z.with_suffix("")
        if not target.exists():
            with zipfile.ZipFile(z) as zf:
                zf.extractall(target)
            print(f"  extracted {z.name}")
    frames = []
    for f in sorted(raw.rglob("*")):
        if f.name.startswith(("~$", ".")) or "__MACOSX" in f.parts:
            continue
        ext = f.suffix.lower()
        if ext in (".csv", ".txt"):
            frames.append((f"raw_{snake(f.stem)}", f, read_csv(f)))
        elif ext in (".xlsx", ".xlsm", ".xls"):
            sheets = pd.read_excel(f, sheet_name=None, dtype=str, keep_default_na=False)
            for sheet, df in sheets.items():
                if df.dropna(how="all").empty:
                    continue
                name = f"raw_{snake(f.stem)}" if len(sheets) == 1 else f"raw_{snake(f.stem)}_{snake(sheet)}"
                frames.append((name[:128], f, df))
    return frames


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project", nargs="?", default="p01", help="schema name (default p01)")
    ap.add_argument("--server", default=r"localhost")
    ap.add_argument("--database", default="PortfolioDB")
    ap.add_argument("--driver", default="ODBC Driver 18 for SQL Server")
    args = ap.parse_args()

    code = args.project.lower()
    if not re.fullmatch(r"p\d{2}", code):
        sys.exit("Project code must look like p01")

    raw = find_raw_folder(code)
    print(f"Project {code}: {raw.relative_to(REPO)}")
    frames = collect_frames(raw)
    if not frames:
        sys.exit("No .csv, .txt or Excel files found in data/raw")

    odbc = (f"DRIVER={{{args.driver}}};SERVER={args.server};DATABASE={args.database};"
            "Trusted_Connection=yes;TrustServerCertificate=yes;")
    engine = create_engine(f"mssql+pyodbc:///?odbc_connect={quote_plus(odbc)}", fast_executemany=True)

    loaded_at = datetime.now().replace(microsecond=0)
    names_used = set()
    with engine.begin() as con:
        con.execute(text("SELECT 1"))
    for table, src, df in frames:
        while table in names_used:
            table = table + "_x"
        names_used.add(table)
        df = df.copy()
        df.columns = unique_cols(df.columns)
        df = df.dropna(how="all")
        df = df.apply(lambda s: s.str.strip() if s.dtype == object else s)
        df["_source_file"] = src.name
        df["_loaded_at"] = loaded_at.isoformat(sep=" ")
        dtypes = {}
        for c in df.columns:
            longest = int(df[c].astype(str).str.len().max() or 1)
            dtypes[c] = NVARCHAR(None) if longest > 4000 else NVARCHAR(max(50, min(4000, longest * 2)))
        df.to_sql(table, engine, schema=code, if_exists="replace", index=False,
                  dtype=dtypes, chunksize=5000)
        with engine.begin() as con:
            n = con.execute(text(f"SELECT COUNT(*) FROM [{code}].[{table}]")).scalar()
            con.execute(text(
                "INSERT INTO meta.load_log (project_code, table_name, source_file, row_count, column_count) "
                "VALUES (:p, :t, :f, :r, :c)"),
                {"p": code, "t": table, "f": src.name, "r": n, "c": len(df.columns) - 2})
        status = "OK" if n == len(df) else f"MISMATCH (file {len(df)})"
        print(f"  {code}.{table:<50} {n:>9,} rows  {len(df.columns) - 2:>3} cols  {status}")
    print("Done.")


if __name__ == "__main__":
    main()
