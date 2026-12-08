"""Build the pre-aggregated tables (replacement for materialized views)."""
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
con = sqlite3.connect(ROOT / "data" / "fires_dw.db")
con.executescript((ROOT / "sql" / "02_summary_tables.sql").read_text(encoding="utf-8"))
for t in ("Agg_Year", "Agg_Province_Decade", "Agg_Cause_Season"):
    print(t, con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0], "rows")
con.commit()
con.close()
