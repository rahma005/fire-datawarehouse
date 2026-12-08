"""Data-quality tests for the warehouse. Run: pytest -q"""
import sqlite3
from pathlib import Path

import pandas as pd
import pytest

from lib.dictionary import data_dictionary
from lib.sqlfile import parse_named_queries

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "fires_dw.db"
RAW = ROOT / "data" / "raw" / "LFD_A02_5999_f.txt"
OLAP = ROOT / "sql" / "olap" / "olap_queries.sql"


@pytest.fixture(scope="module")
def con():
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    yield c
    c.close()


def one(con, sql):
    return con.execute(sql).fetchone()[0]


# ------------------------------------------------------------- source vs warehouse
def test_row_count_matches_source(con):
    raw = pd.read_csv(RAW, dtype=str, keep_default_na=False).drop_duplicates()
    assert one(con, "SELECT COUNT(*) FROM Fact_Fire") == len(raw)


def test_total_area_matches_source(con):
    raw = pd.read_csv(RAW, dtype=str, keep_default_na=False).drop_duplicates()
    assert one(con, "SELECT SUM(area_ha) FROM Fact_Fire") == pytest.approx(raw["Dimension"].astype(float).sum(), rel=1e-9)


# ---------------------------------------------------------------------- integrity
@pytest.mark.parametrize("fk, dim", [("time_key", "Dim_Time"), ("location_key", "Dim_Location"),
                                     ("ecology_key", "Dim_Ecology"), ("cause_key", "Dim_Cause")])
def test_no_orphan_keys(con, fk, dim):
    assert one(con, f"SELECT COUNT(*) FROM Fact_Fire WHERE {fk} NOT IN (SELECT {fk} FROM {dim})") == 0


@pytest.mark.parametrize("table, key", [("Fact_Fire", "fire_key"), ("Dim_Time", "time_key"),
                                        ("Dim_Location", "location_key"), ("Dim_Ecology", "ecology_key"),
                                        ("Dim_Cause", "cause_key")])
def test_keys_unique(con, table, key):
    assert one(con, f"SELECT COUNT(*) - COUNT(DISTINCT {key}) FROM {table}") == 0


def test_required_measures_present(con):
    assert one(con, "SELECT COUNT(*) FROM Fact_Fire WHERE area_ha IS NULL OR area_ha < 200") == 0


# ------------------------------------------------------------------ value domains
def test_cause_groups_valid(con):
    groups = {r[0] for r in con.execute("SELECT DISTINCT cause_group FROM Dim_Cause")}
    assert groups <= {"Natural", "Human", "Unknown"}


def test_decade_matches_year(con):
    bad = one(con, "SELECT COUNT(*) FROM Dim_Time WHERE decade != (year / 10 * 10) || 's'")
    assert bad == 0


def test_coordinates_inside_canada(con):
    bad = one(con, """SELECT COUNT(*) FROM Fact_Fire WHERE latitude IS NOT NULL
                      AND (latitude NOT BETWEEN 41 AND 84 OR longitude NOT BETWEEN -142 AND -52)""")
    assert bad == 0


def test_detection_delay_range(con):
    assert one(con, "SELECT COUNT(*) FROM Fact_Fire WHERE detection_delay_days < 0 OR detection_delay_days > 365") == 0


# ---------------------------------------------------------------------- enrichment
def test_ecozone_names_complete(con):
    assert one(con, "SELECT COUNT(*) FROM Dim_Ecology WHERE ecozone_name IS NULL OR ecozone_name LIKE 'Other%'") == 0


def test_ecozone_names_match_geography(con):
    """Cross-check the code -> name mapping: some ecozones exist only in certain provinces."""
    def provinces(name):
        return {r[0] for r in con.execute("""
            SELECT DISTINCT l.province_code FROM Fact_Fire f
            JOIN Dim_Ecology e USING (ecology_key) JOIN Dim_Location l USING (location_key)
            WHERE e.ecozone_name = ?""", (name,))}
    assert provinces("Pacific Maritime") <= {"BC"}
    assert provinces("Atlantic Maritime") <= {"NB", "NS", "PQ", "NF"}
    assert provinces("Prairies") <= {"AB", "SK", "MB"}
    assert provinces("Mixedwood Plains") <= {"ON", "PQ"}


def test_location_type_complete(con):
    assert one(con, "SELECT COUNT(*) FROM Dim_Location WHERE location_type IS NULL OR region_label IS NULL") == 0


# ----------------------------------------------------------- summary tables / docs
def test_summary_tables_match_fact(con):
    n, a = con.execute("SELECT COUNT(*), SUM(area_ha) FROM Fact_Fire").fetchone()
    for table in ("Agg_Year", "Agg_Province_Decade", "Agg_Cause_Season"):
        n2, a2 = con.execute(f"SELECT SUM(nb_fires), SUM(total_area_ha) FROM {table}").fetchone()
        assert n2 == n and a2 == pytest.approx(a), table


def test_data_dictionary_complete():
    dd = data_dictionary(DB)
    assert dd[dd["description"] == ""].empty, dd[dd["description"] == ""][["table", "column"]].values.tolist()


def test_olap_queries_run_and_return_rows(con):
    queries = parse_named_queries(OLAP.read_text(encoding="utf-8"))
    assert len(queries) >= 9
    for q in queries:
        rows = con.execute(q["sql"]).fetchall()
        assert rows, f"{q['name']} returned no rows"


def test_climate_table_if_loaded(con):
    if not con.execute("SELECT 1 FROM sqlite_master WHERE name='Dim_Climate'").fetchone():
        pytest.skip("Dim_Climate not loaded (optional)")
    assert one(con, "SELECT COUNT(*) FROM Dim_Climate WHERE province_code NOT IN (SELECT province_code FROM Dim_Location)") == 0
    assert one(con, "SELECT COUNT(*) - COUNT(DISTINCT province_code || '-' || year) FROM Dim_Climate") == 0
