"""Add readable labels to the dimensions. Run after etl_fires.py (safe to re-run).

* Dim_Ecology.ecozone_name : official name of the ecozone (National Ecological Framework
  for Canada, 1995: 15 terrestrial ecozones; code 0 = unknown in the source data)
* Dim_Location.location_type : Province / Territory / National park
* Dim_Location.region_label  : readable region, e.g. 'AB - region 10'
"""
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "fires_dw.db"

ECOZONES = {
    0: "Unknown", 1: "Arctic Cordillera", 2: "Northern Arctic", 3: "Southern Arctic",
    4: "Taiga Plains", 5: "Taiga Shield", 6: "Boreal Shield", 7: "Atlantic Maritime",
    8: "Mixedwood Plains", 9: "Boreal Plains", 10: "Prairies", 11: "Taiga Cordillera",
    12: "Boreal Cordillera", 13: "Pacific Maritime", 14: "Montane Cordillera", 15: "Hudson Plains",
}
LOCATION_TYPE = {"NP": "National park", "WBNP": "National park", "YK": "Territory", "NWT": "Territory"}


def add_column(con, table, column, decl):
    if column not in [r[1] for r in con.execute(f"PRAGMA table_info({table})")]:
        con.execute(f"ALTER TABLE {table} ADD COLUMN {column} {decl}")


def main():
    con = sqlite3.connect(DB)
    add_column(con, "Dim_Ecology", "ecozone_name", "TEXT")
    add_column(con, "Dim_Location", "location_type", "TEXT")
    add_column(con, "Dim_Location", "region_label", "TEXT")

    con.executemany("UPDATE Dim_Ecology SET ecozone_name = ? WHERE ecozone = ?",
                    [(name, code) for code, name in ECOZONES.items()])
    con.execute("UPDATE Dim_Ecology SET ecozone_name = 'Other (code ' || ecozone || ')' "
                "WHERE ecozone_name IS NULL")

    con.execute("UPDATE Dim_Location SET location_type = 'Province'")
    con.executemany("UPDATE Dim_Location SET location_type = ? WHERE province_code = ?",
                    [(t, code) for code, t in LOCATION_TYPE.items()])
    con.execute("""UPDATE Dim_Location SET region_label = province_code ||
                   CASE WHEN region = 'Unknown' THEN ' - unknown region'
                        ELSE ' - region ' || region END""")
    con.commit()
    print("Ecozone names set:", con.execute(
        "SELECT COUNT(DISTINCT ecozone_name) FROM Dim_Ecology").fetchone()[0], "distinct")
    print("Location types:", dict(con.execute(
        "SELECT location_type, COUNT(*) FROM Dim_Location GROUP BY 1").fetchall()))
    con.close()


if __name__ == "__main__":
    main()
