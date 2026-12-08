"""Shared database helpers for every page of the app."""
import sqlite3
from pathlib import Path

import pandas as pd
import streamlit as st

from lib.sqlfile import parse_named_queries

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "fires_dw.db"
OLAP_SQL = ROOT / "sql" / "olap" / "olap_queries.sql"
ETL_LOG = ROOT / "docs" / "etl_log.txt"

SEASON_ORDER = ["Spring", "Summer", "Autumn", "Winter", "Unknown"]
SIZE_ORDER = ["200-999 ha", "1,000-9,999 ha", "10,000-99,999 ha", "100,000+ ha"]
MONTH_ORDER = ["January", "February", "March", "April", "May", "June", "July",
               "August", "September", "October", "November", "December", "Unknown"]

FROM_CLAUSE = """
FROM Fact_Fire f
JOIN Dim_Time     t ON f.time_key     = t.time_key
JOIN Dim_Location l ON f.location_key = l.location_key
JOIN Dim_Cause    c ON f.cause_key    = c.cause_key
JOIN Dim_Ecology  e ON f.ecology_key  = e.ecology_key
"""


@st.cache_data(show_spinner=False)
def run_query(sql: str, params: tuple = ()) -> pd.DataFrame:
    """Run a read-only query and return a DataFrame."""
    with sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True) as con:
        return pd.read_sql_query(sql, con, params=params)


@st.cache_data(show_spinner=False)
def load_options() -> dict:
    return {
        "years": run_query("SELECT MIN(year) lo, MAX(year) hi FROM Dim_Time").iloc[0].to_dict(),
        "provinces": run_query(
            "SELECT DISTINCT province_name FROM Dim_Location ORDER BY 1")["province_name"].tolist(),
        "causes": run_query(
            "SELECT DISTINCT cause_group FROM Dim_Cause ORDER BY 1")["cause_group"].tolist(),
    }


def build_where(year_range, provinces, causes, sizes):
    """Return (WHERE clause, params). Always parameterised, never f-string user input."""
    clauses, params = ["t.year BETWEEN ? AND ?"], [year_range[0], year_range[1]]
    for col, values in (("l.province_name", provinces),
                        ("c.cause_group", causes),
                        ("f.size_category", sizes)):
        if values:
            clauses.append(f"{col} IN ({','.join('?' * len(values))})")
            params += list(values)
    return "WHERE " + " AND ".join(clauses), tuple(params)


@st.cache_data(show_spinner=False)
def load_named_queries(path: str = str(OLAP_SQL)) -> list[dict]:
    """Parse sql/olap/olap_queries.sql (see lib/sqlfile.py for the format)."""
    return parse_named_queries(Path(path).read_text(encoding="utf-8"))
