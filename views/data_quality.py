"""Data quality report built from the warehouse itself plus the ETL log."""
import pandas as pd
import plotly.express as px
import streamlit as st

from lib.db import ETL_LOG, run_query

st.title("Data quality")
st.write("What was missing or inconsistent in the source data, and how the ETL handled it.")

dq = run_query("""
    SELECT COUNT(*) AS total,
           SUM(CASE WHEN t.month IS NULL THEN 1 ELSE 0 END)               AS date_unknown,
           SUM(f.flag_location_unknown)                                    AS location_unknown,
           SUM(CASE WHEN f.detection_delay_days IS NULL THEN 1 ELSE 0 END) AS delay_missing,
           SUM(f.flag_date_mismatch)                                       AS date_mismatch
    FROM Fact_Fire f JOIN Dim_Time t ON f.time_key = t.time_key""").iloc[0]

total = int(dq["total"])
completeness = pd.DataFrame({
    "Field": ["Start date (month/day)", "Coordinates", "Detection delay"],
    "Complete (%)": [100 * (1 - dq["date_unknown"] / total),
                     100 * (1 - dq["location_unknown"] / total),
                     100 * (1 - dq["delay_missing"] / total)],
    "Missing rows": [int(dq["date_unknown"]), int(dq["location_unknown"]), int(dq["delay_missing"])],
})

c1, c2, c3, c4 = st.columns(4)
c1.metric("Fires loaded", f"{total:,}")
c2.metric("Unknown start date", f"{int(dq['date_unknown']):,}")
c3.metric("Unknown coordinates", f"{int(dq['location_unknown']):,}")
c4.metric("Delay not available", f"{100 * dq['delay_missing'] / total:.0f}%")

fig = px.bar(completeness, x="Complete (%)", y="Field", orientation="h", range_x=[0, 100],
             text=completeness["Complete (%)"].round(1).astype(str) + "%")
fig.update_layout(yaxis_title=None, margin=dict(t=10))
st.plotly_chart(fig, width="stretch")
st.caption(f"{int(dq['date_mismatch'])} fires have a start date that disagrees with year/month/day; "
           "they are flagged in the fact table and the year/month/day columns win.")

st.subheader("Warehouse tables")
tables = run_query("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' "
                   "ORDER BY name")["name"].tolist()
counts = [{"Table": t, "Rows": int(run_query(f"SELECT COUNT(*) AS n FROM {t}").iloc[0]["n"])}
          for t in tables]
st.dataframe(pd.DataFrame(counts), hide_index=True, width="content")

st.subheader("Validation (source vs warehouse)")
v = run_query("SELECT COUNT(*) AS fires, SUM(area_ha) AS area FROM Fact_Fire").iloc[0]
orphans = run_query("""
    SELECT (SELECT COUNT(*) FROM Fact_Fire WHERE time_key     NOT IN (SELECT time_key FROM Dim_Time))     AS t,
           (SELECT COUNT(*) FROM Fact_Fire WHERE location_key NOT IN (SELECT location_key FROM Dim_Location)) AS l,
           (SELECT COUNT(*) FROM Fact_Fire WHERE ecology_key  NOT IN (SELECT ecology_key FROM Dim_Ecology))  AS e,
           (SELECT COUNT(*) FROM Fact_Fire WHERE cause_key    NOT IN (SELECT cause_key FROM Dim_Cause))     AS c""").iloc[0]
st.write(f"Orphan foreign keys: **{int(orphans.sum())}** (time {int(orphans['t'])}, "
         f"location {int(orphans['l'])}, ecology {int(orphans['e'])}, cause {int(orphans['c'])}). "
         f"Total burned area in the fact table: **{v['area']:,.1f} ha**.")

with st.expander("Full ETL log"):
    if ETL_LOG.exists():
        st.code(ETL_LOG.read_text(encoding="utf-8"), language="text")
    else:
        st.info("docs/etl_log.txt not found. Run etl/etl_fires.py to generate it.")
