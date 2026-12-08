"""
ETL - Canadian Large Fire Database (LFD_A02_5999_f.txt)
Usage:   python etl_fires.py [path_to_txt]      (default: LFD_A02_5999_f.txt)
Output:  fires_dw.db (SQLite data warehouse) + etl_log.txt
Needs:   pip install pandas numpy
"""
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data" / "raw" / "LFD_A02_5999_f.txt"
DB = ROOT / "data" / "fires_dw.db"
LOG = ROOT / "docs" / "etl_log.txt"

log_lines = []


def say(msg):
    print(msg)
    log_lines.append(msg)


# ---------------------------------------------------------------------
# 1. EXTRACT  - read everything as text so nothing is guessed/broken
# ---------------------------------------------------------------------
say("=== 1. EXTRACT ===")
raw = pd.read_csv(SRC, dtype=str, keep_default_na=False)
raw.columns = [c.strip() for c in raw.columns]
raw = raw.apply(lambda s: s.str.strip())
say(f"Rows read: {len(raw)}   Columns: {len(raw.columns)}")

# ---------------------------------------------------------------------
# 2. TRANSFORM (cleaning)
# ---------------------------------------------------------------------
say("\n=== 2. TRANSFORM : cleaning ===")
df = raw.copy()

# 2.1 exact duplicates
n = len(df)
df = df.drop_duplicates().reset_index(drop=True)
say(f"2.1 Exact duplicate rows removed: {n - len(df)}")

# 2.2 'NA' / empty text -> real missing values
df = df.replace({"NA": np.nan, "": np.nan})

# 2.3 numeric columns
for c in ["Annee", "Mois", "Jour"]:
    df[c] = pd.to_numeric(df[c], errors="coerce")
for c in ["Latitude", "Longitude", "Dimension"]:
    df[c] = pd.to_numeric(df[c], errors="coerce")
for c in ["Ecozone", "Ecoregion", "Ecodistrict"]:
    df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0).astype(int)  # 0 = unknown


# 2.4 dates: '5/15/59' -> 1959-05-15 (we force the century: all data is 19xx)
def parse_mdy(s):
    parts = s.str.split("/", expand=True)
    m, d, y = (pd.to_numeric(parts[i], errors="coerce") for i in range(3))
    out = pd.to_datetime(dict(year=1900 + y, month=m, day=d), errors="coerce")
    return out  # '0/0/00' -> NaT automatically (month 0 is invalid)


d_start = parse_mdy(df["Date_debut"])
d_detect = parse_mdy(df["Date_detect"])
say(f"2.4 Date_debut unknown ('0/0/00'): {d_start.isna().sum()}")
say(f"    Date_detect unknown ('0/0/00'): {d_detect.isna().sum()}")

# Date rebuilt from Annee/Mois/Jour
d_ymd = pd.to_datetime(
    dict(year=df["Annee"], month=df["Mois"], day=df["Jour"]), errors="coerce"
)
# Rule: Annee is clean (1959-1999) so Annee/Mois/Jour is the main date;
# Date_debut is only a fallback. Disagreements are flagged, not hidden.
full_date = d_ymd.fillna(d_start)
df["flag_date_mismatch"] = (
    d_start.notna() & d_ymd.notna() & (d_start != d_ymd)
).astype(int)
say(f"    Rows where Date_debut disagrees with Annee/Mois/Jour (flagged, Annee wins): "
    f"{df['flag_date_mismatch'].sum()}")
say(f"    Rows with NO usable full date (kept, year-only): {full_date.isna().sum()}")

# 2.5 coordinates: 0 or outside Canada -> NULL
bad_loc = (
    (df["Latitude"] == 0) | (df["Longitude"] == 0)
    | ~df["Latitude"].between(40, 85) | ~df["Longitude"].between(-142, -50)
)
df["flag_location_unknown"] = bad_loc.astype(int)
df.loc[bad_loc, ["Latitude", "Longitude"]] = np.nan
say(f"2.5 Rows with unknown location (lat/long set to NULL): {bad_loc.sum()}")

# 2.6 detection delay (days); negative or > 1 year = data error -> NULL
delay = (d_detect - full_date).dt.days
neg = (delay < 0) | (delay > 365)
delay[neg] = np.nan
say(f"2.6 Impossible detection delays (<0 or >365 days) set to NULL: {neg.sum()}")

# 2.7 text columns -> 'Unknown' member for dimensions
df["Region"] = df["Region"].replace({"0": np.nan}).fillna("Unknown")
df["Zone"] = df["Zone"].fillna("Unknown")
say("2.7 Region/Zone missing values replaced by 'Unknown'")

# ---------------------------------------------------------------------
# 3. TRANSFORM (enrichment)
# ---------------------------------------------------------------------
say("\n=== 3. TRANSFORM : enrichment ===")

PROVINCES = {
    "AB": "Alberta", "BC": "British Columbia", "MB": "Manitoba",
    "NB": "New Brunswick", "NF": "Newfoundland", "NS": "Nova Scotia",
    "NWT": "Northwest Territories", "ON": "Ontario", "PQ": "Quebec",
    "SK": "Saskatchewan", "YK": "Yukon",
    "NP": "National Parks (Parks Canada)",        # assumption - check with your teacher
    "WBNP": "Wood Buffalo National Park",
}
CAUSES = {
    "LTG": ("Lightning", "Natural"),
    "MAN": ("Human-caused", "Human"),
    "MAN-PB": ("Human - prescribed burn", "Human"),
    "UNK": ("Unknown", "Unknown"),
}
MONTHS = ["Unknown", "January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]


def season(m):
    if pd.isna(m):
        return "Unknown"
    return {12: "Winter", 1: "Winter", 2: "Winter", 3: "Spring", 4: "Spring",
            5: "Spring", 6: "Summer", 7: "Summer", 8: "Summer", 9: "Autumn",
            10: "Autumn", 11: "Autumn"}[int(m)]


def size_cat(a):
    if a < 1000:
        return "200-999 ha"
    if a < 10000:
        return "1,000-9,999 ha"
    if a < 100000:
        return "10,000-99,999 ha"
    return "100,000+ ha"


# time attributes (from the final date; year-only when the date is unknown)
df["t_date"] = full_date
df["t_year"] = full_date.dt.year.fillna(df["Annee"]).astype(int)
df["t_month"] = full_date.dt.month
df["t_day"] = full_date.dt.day
# year-only rows: keep the month if the source gave one
df.loc[full_date.isna() & (df["Mois"] > 0), "t_month"] = df["Mois"]
df["delay"] = delay
df["detect_date"] = d_detect
df["size_category"] = df["Dimension"].apply(size_cat)
say("3.1 Added: season, decade, fire size category, detection delay")
say(f"3.2 Cause codes mapped to labels: {df['Cause'].unique().tolist()}")
unknown_prov = set(df["Province"]) - set(PROVINCES)
say(f"3.3 Province codes without a full name: {unknown_prov or 'none'}")

# ---------------------------------------------------------------------
# 4. BUILD DIMENSIONS + FACT (surrogate keys)
# ---------------------------------------------------------------------
say("\n=== 4. BUILD DIMENSIONS & FACT ===")


def make_dim(frame, cols, key):
    """Distinct combinations of cols -> dimension table with surrogate key."""
    tmp = frame[cols].copy()
    tmp["_k"] = ["|".join(map(str, row)) for row in tmp.itertuples(index=False)]
    dim = tmp.drop_duplicates("_k").reset_index(drop=True)
    dim.insert(0, key, np.arange(1, len(dim) + 1))
    mapping = dict(zip(dim["_k"], dim[key]))
    fk = tmp["_k"].map(mapping)
    return dim.drop(columns="_k"), fk


# Dim_Time
dim_time, df["time_key"] = make_dim(df, ["t_date", "t_year", "t_month", "t_day"], "time_key")
dim_time = dim_time.rename(columns={"t_date": "full_date", "t_year": "year",
                                    "t_month": "month", "t_day": "day"})
dim_time["full_date"] = dim_time["full_date"].dt.strftime("%Y-%m-%d")
dim_time["month_name"] = dim_time["month"].apply(lambda m: MONTHS[0 if pd.isna(m) else int(m)])
dim_time["season"] = dim_time["month"].apply(season)
dim_time["decade"] = (dim_time["year"] // 10 * 10).astype(str) + "s"
dim_time = dim_time[["time_key", "full_date", "year", "month", "month_name",
                     "day", "season", "decade"]]

# Dim_Location
df["province_code"] = df["Province"]
df["province_name"] = df["Province"].map(PROVINCES).fillna(df["Province"])
dim_loc, df["location_key"] = make_dim(
    df, ["province_code", "province_name", "Region", "Zone"], "location_key")
dim_loc = dim_loc.rename(columns={"Region": "region", "Zone": "zone"})

# Dim_Ecology
dim_eco, df["ecology_key"] = make_dim(df, ["Ecozone", "Ecoregion", "Ecodistrict"], "ecology_key")
dim_eco = dim_eco.rename(columns={"Ecozone": "ecozone", "Ecoregion": "ecoregion",
                                  "Ecodistrict": "ecodistrict"})

# Dim_Cause
df["cause_label"] = df["Cause"].map(lambda c: CAUSES.get(c, ("Unknown", "Unknown"))[0])
df["cause_group"] = df["Cause"].map(lambda c: CAUSES.get(c, ("Unknown", "Unknown"))[1])
dim_cause, df["cause_key"] = make_dim(df, ["Cause", "cause_label", "cause_group"], "cause_key")
dim_cause = dim_cause.rename(columns={"Cause": "cause_code"})

# Fact_Fire
fact = pd.DataFrame({
    "fire_key": np.arange(1, len(df) + 1),
    "fire_id_source": df["Id.feu"],
    "time_key": df["time_key"],
    "location_key": df["location_key"],
    "ecology_key": df["ecology_key"],
    "cause_key": df["cause_key"],
    "latitude": df["Latitude"],
    "longitude": df["Longitude"],
    "area_ha": df["Dimension"],
    "size_category": df["size_category"],
    "detect_date": df["detect_date"].dt.strftime("%Y-%m-%d"),
    "detection_delay_days": df["delay"].astype("Int64"),
    "flag_location_unknown": df["flag_location_unknown"],
    "flag_date_mismatch": df["flag_date_mismatch"],
})
for name, t in [("Dim_Time", dim_time), ("Dim_Location", dim_loc),
                ("Dim_Ecology", dim_eco), ("Dim_Cause", dim_cause), ("Fact_Fire", fact)]:
    say(f"{name:13s}: {len(t):6d} rows")

# ---------------------------------------------------------------------
# 5. LOAD  (schema is plain SQL in 01_schema.sql)
# ---------------------------------------------------------------------
say("\n=== 5. LOAD ===")
con = sqlite3.connect(DB)
con.execute("PRAGMA foreign_keys = ON")
con.executescript((ROOT / "sql" / "01_schema.sql").read_text(encoding="utf-8"))
for name, t in [("Dim_Time", dim_time), ("Dim_Location", dim_loc),
                ("Dim_Ecology", dim_eco), ("Dim_Cause", dim_cause), ("Fact_Fire", fact)]:
    t.to_sql(name, con, if_exists="append", index=False)
con.commit()
say(f"Loaded into {DB.name}")

# ---------------------------------------------------------------------
# 6. VALIDATE
# ---------------------------------------------------------------------
say("\n=== 6. VALIDATE ===")
q = lambda sql: con.execute(sql).fetchone()[0]
say(f"Source rows (raw)            : {len(raw)}")
say(f"Fact_Fire rows               : {q('SELECT COUNT(*) FROM Fact_Fire')}")
say(f"Orphan time keys             : {q('SELECT COUNT(*) FROM Fact_Fire f LEFT JOIN Dim_Time d USING(time_key) WHERE d.time_key IS NULL')}")
say(f"Orphan location keys         : {q('SELECT COUNT(*) FROM Fact_Fire f LEFT JOIN Dim_Location d USING(location_key) WHERE d.location_key IS NULL')}")
say(f"Orphan ecology keys          : {q('SELECT COUNT(*) FROM Fact_Fire f LEFT JOIN Dim_Ecology d USING(ecology_key) WHERE d.ecology_key IS NULL')}")
say(f"Orphan cause keys            : {q('SELECT COUNT(*) FROM Fact_Fire f LEFT JOIN Dim_Cause d USING(cause_key) WHERE d.cause_key IS NULL')}")
say(f"Total area in fact (ha)      : {q('SELECT ROUND(SUM(area_ha),1) FROM Fact_Fire')}")
say(f"Total area in source (ha)    : {round(df['Dimension'].sum(), 1)}")
con.close()

LOG.write_text("\n".join(log_lines), encoding="utf-8")
say("\nETL finished OK.")