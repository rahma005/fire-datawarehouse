"""OPTIONAL second data source: climate by province and year -> table Dim_Climate.

Usage:  python etl/add_climate_data.py path/to/climate.csv

Expected CSV columns (one row per province, year and optionally per weather station):
    province         AB, BC, MB, NB, NS, ON, SK ...  (ECCC codes NL, NT, YT, QC are accepted)
    year             e.g. 1985
    mean_temp_c      mean annual temperature in degrees C
    total_precip_mm  total annual precipitation in mm (may be empty)
Several rows for the same province and year (stations) are averaged.

Suggested source: Environment and Climate Change Canada, Adjusted and Homogenized Canadian
Climate Data (AHCCD), annual values by station. Read the data licence before reusing it.
"""
import sqlite3
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "fires_dw.db"
CODE_MAP = {"NL": "NF", "NT": "NWT", "YT": "YK", "QC": "PQ"}  # ECCC code -> code used in this warehouse
REQUIRED = ["province", "year", "mean_temp_c", "total_precip_mm"]


def main(csv_path: str):
    df = pd.read_csv(csv_path)
    df.columns = [c.strip().lower() for c in df.columns]
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        sys.exit(f"Missing column(s) {missing}. Expected: {REQUIRED}")

    df["province_code"] = df["province"].astype(str).str.strip().str.upper().replace(CODE_MAP)
    df["year"] = pd.to_numeric(df["year"], errors="coerce")
    df = df.dropna(subset=["year"]).astype({"year": int})

    con = sqlite3.connect(DB)
    provinces = {r[0] for r in con.execute("SELECT DISTINCT province_code FROM Dim_Location")}
    y_lo, y_hi = con.execute("SELECT MIN(year), MAX(year) FROM Dim_Time").fetchone()
    kept = df[df["province_code"].isin(provinces) & df["year"].between(y_lo, y_hi)]
    print(f"{len(df)} rows read, {len(kept)} kept (provinces in the warehouse, years {y_lo}-{y_hi})")
    if kept.empty:
        sys.exit("Nothing to load: check province codes and years.")

    out = (kept.groupby(["province_code", "year"])
           .agg(mean_temp_c=("mean_temp_c", "mean"), total_precip_mm=("total_precip_mm", "mean"),
                nb_stations=("mean_temp_c", "count"))
           .round(2).reset_index())
    con.execute("DROP TABLE IF EXISTS Dim_Climate")
    con.execute("""CREATE TABLE Dim_Climate (
        province_code TEXT NOT NULL, year INTEGER NOT NULL,
        mean_temp_c REAL, total_precip_mm REAL, nb_stations INTEGER,
        PRIMARY KEY (province_code, year))""")
    out.to_sql("Dim_Climate", con, if_exists="append", index=False)
    con.commit()
    print(f"Dim_Climate loaded: {len(out)} province-year rows, provinces: {sorted(out.province_code.unique())}")
    con.close()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
