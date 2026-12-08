"""Data dictionary: column descriptions + live structure read from the database."""
import sqlite3
from pathlib import Path

import pandas as pd

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "fires_dw.db"

TABLE_ORDER = ["Fact_Fire", "Dim_Time", "Dim_Location", "Dim_Ecology", "Dim_Cause",
               "Dim_Climate", "Agg_Year", "Agg_Province_Decade", "Agg_Cause_Season"]

TABLE_DESCRIPTIONS = {
    "Fact_Fire": "Fact table. Grain: one row = one fire over 200 ha.",
    "Dim_Time": "Time dimension. Hierarchy: decade > year > season > month > day.",
    "Dim_Location": "Location dimension. Hierarchy: location type > province > region.",
    "Dim_Ecology": "Ecology dimension. Hierarchy: ecozone > ecoregion > ecodistrict.",
    "Dim_Cause": "Cause dimension. Hierarchy: cause group > cause.",
    "Dim_Climate": "Optional second source: annual climate per province (loaded by etl/add_climate_data.py).",
    "Agg_Year": "Pre-aggregated: fires and burned area per year (replaces a materialized view).",
    "Agg_Province_Decade": "Pre-aggregated: fires and burned area per province and decade.",
    "Agg_Cause_Season": "Pre-aggregated: fires and burned area per cause group and season.",
}

DESCRIPTIONS = {
    "Fact_Fire": {
        "fire_key": "Surrogate key, unique per fire.",
        "fire_id_source": "Original fire identifier (Id.feu). Not unique in the source.",
        "time_key": "Foreign key to Dim_Time.",
        "location_key": "Foreign key to Dim_Location.",
        "ecology_key": "Foreign key to Dim_Ecology.",
        "cause_key": "Foreign key to Dim_Cause.",
        "latitude": "Latitude in decimal degrees. NULL when unknown in the source.",
        "longitude": "Longitude in decimal degrees. NULL when unknown in the source.",
        "area_ha": "MEASURE. Area burned in hectares.",
        "size_category": "Size class: 200-999, 1,000-9,999, 10,000-99,999 or 100,000+ ha.",
        "detect_date": "Date the fire was detected. NULL when unknown.",
        "detection_delay_days": "MEASURE. Days between start date and detection. NULL when unknown or impossible (<0 or >365).",
        "flag_location_unknown": "1 when the source coordinates were 0 (set to NULL).",
        "flag_date_mismatch": "1 when the start date disagrees with the year/month/day columns (year/month/day win).",
    },
    "Dim_Time": {
        "time_key": "Surrogate key.",
        "full_date": "Full start date (YYYY-MM-DD). NULL when the day or month is unknown.",
        "year": "Calendar year (1959-1999).",
        "month": "Month number 1-12. NULL when unknown.",
        "month_name": "Month name, or 'Unknown'.",
        "day": "Day of month. NULL when unknown.",
        "season": "Winter, Spring, Summer, Autumn or Unknown.",
        "decade": "Decade label, e.g. '1980s'.",
    },
    "Dim_Location": {
        "location_key": "Surrogate key.",
        "province_code": "Province, territory or park code as in the source (AB, BC, NWT, PQ, NF...).",
        "province_name": "Full name of the province, territory or park.",
        "region": "Region code from the source, unique within a province. 'Unknown' when missing.",
        "zone": "Zone code from the source: INT or EXT (likely intensive or extensive fire protection zone; confirm in the dataset documentation) or Unknown.",
        "location_type": "Province, Territory or National park (added by etl/enrich_dimensions.py).",
        "region_label": "Readable region, e.g. 'AB - region 10' (added by etl/enrich_dimensions.py).",
    },
    "Dim_Ecology": {
        "ecology_key": "Surrogate key.",
        "ecozone": "Ecozone code 1-15 (National Ecological Framework for Canada). 0 = unknown.",
        "ecoregion": "Ecoregion code. 0 = unknown.",
        "ecodistrict": "Ecodistrict code. 0 = unknown.",
        "ecozone_name": "Official ecozone name (added by etl/enrich_dimensions.py).",
    },
    "Dim_Cause": {
        "cause_key": "Surrogate key.",
        "cause_code": "Source code: LTG, MAN, MAN-PB or UNK.",
        "cause_label": "Readable cause: Lightning, Human-caused, Human - prescribed burn, Unknown.",
        "cause_group": "Natural, Human or Unknown.",
    },
    "Dim_Climate": {
        "province_code": "Province code (same codes as Dim_Location).",
        "year": "Calendar year.",
        "mean_temp_c": "Mean annual temperature in degrees C (average over stations).",
        "total_precip_mm": "Total annual precipitation in mm (average over stations).",
        "nb_stations": "Number of station rows averaged.",
    },
    "Agg_Year": {"year": "Calendar year.", "nb_fires": "Number of fires.",
                 "total_area_ha": "Total area burned in hectares."},
    "Agg_Province_Decade": {"province_code": "Province code.", "province_name": "Province name.",
                            "decade": "Decade label.", "nb_fires": "Number of fires.",
                            "total_area_ha": "Total area burned in hectares."},
    "Agg_Cause_Season": {"cause_group": "Natural, Human or Unknown.", "season": "Season.",
                         "nb_fires": "Number of fires.", "total_area_ha": "Total area burned in hectares."},
}


def data_dictionary(db_path: Path = DB_PATH) -> pd.DataFrame:
    """One row per column of every table in the database."""
    rows = []
    with sqlite3.connect(f"file:{db_path}?mode=ro", uri=True) as con:
        tables = [r[0] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
        tables.sort(key=lambda t: TABLE_ORDER.index(t) if t in TABLE_ORDER else 99)
        for t in tables:
            for _cid, name, ctype, notnull, _dflt, pk in con.execute(f"PRAGMA table_info({t})"):
                rows.append({"table": t, "column": name, "type": ctype or "",
                             "required": "yes" if (notnull or pk) else "no",
                             "description": DESCRIPTIONS.get(t, {}).get(name, "")})
    return pd.DataFrame(rows)
