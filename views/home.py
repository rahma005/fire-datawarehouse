"""Project presentation page: idea, architecture, schema, key findings, limits."""
import streamlit as st

from lib.db import run_query

# Edit this list with your real names.
TEAM = [
    ("Data Engineer", "ETL: cleaning and loading", "Member 1"),
    ("Data Modeler", "Star schema and keys", "Member 2"),
    ("OLAP / SQL Analyst", "KPI and OLAP queries", "Member 3"),
    ("Dashboard and Docs lead", "Streamlit app, GitHub, report", "Member 4"),
]

st.title("🔥 Canadian Large Fires Data Warehouse")
st.markdown(
    "A data warehouse built on the **Canadian Large Fire Database** (fires over 200 hectares, "
    "1959-1999). It turns one flat file into a star schema that supports OLAP analysis "
    "(roll-up, drill-down, slice, dice, pivot) through this interactive app.")

# ----------------------------------------------------------------- key findings
totals = run_query("SELECT COUNT(*) AS n, SUM(area_ha) AS a FROM Fact_Fire").iloc[0]
cause = run_query("SELECT cause_group, nb_fires, total_area_ha FROM ("
                  "SELECT cause_group, SUM(nb_fires) nb_fires, SUM(total_area_ha) total_area_ha "
                  "FROM Agg_Cause_Season GROUP BY cause_group)")
decade = run_query("SELECT decade, SUM(nb_fires) AS nb_fires, SUM(total_area_ha) AS area "
                   "FROM Agg_Province_Decade GROUP BY decade ORDER BY area DESC")
province = run_query("SELECT province_name, SUM(total_area_ha) AS area "
                     "FROM Agg_Province_Decade GROUP BY province_name ORDER BY area DESC")
biggest = run_query("""
    SELECT f.area_ha, t.year, l.province_name, c.cause_label
    FROM Fact_Fire f JOIN Dim_Time t USING (time_key)
    JOIN Dim_Location l USING (location_key) JOIN Dim_Cause c USING (cause_key)
    ORDER BY f.area_ha DESC LIMIT 1""").iloc[0]
natural = cause[cause["cause_group"] == "Natural"].iloc[0]

st.header("Key findings")
c1, c2, c3, c4 = st.columns(4)
c1.metric("Fires in the warehouse", f"{int(totals['n']):,}")
c2.metric("Area burned (ha)", f"{totals['a']:,.0f}")
c3.metric("Natural-cause share of area", f"{100 * natural['total_area_ha'] / totals['a']:.0f}%",
          f"{100 * natural['nb_fires'] / totals['n']:.0f}% of fires", delta_color="off")
c4.metric("Worst decade (area burned)", decade.iloc[0]["decade"])
st.markdown(
    f"- **{province.iloc[0]['province_name']}** has the largest burned area "
    f"({province.iloc[0]['area']:,.0f} ha).\n"
    f"- The single largest fire burned **{biggest['area_ha']:,.0f} ha** "
    f"({biggest['province_name']}, {int(biggest['year'])}, {biggest['cause_label'].lower()}).\n"
    f"- Natural causes (lightning) start {100 * natural['nb_fires'] / totals['n']:.0f}% of the fires "
    f"but burn {100 * natural['total_area_ha'] / totals['a']:.0f}% of the area: "
    f"the biggest fires are mostly lightning fires.")

# ------------------------------------------------------------------ architecture
st.header("How it works")
st.graphviz_chart("""
digraph G {
  rankdir=LR; bgcolor="transparent";
  node [shape=box, style="rounded,filled", fillcolor="#EEF2F7", color="#8899AA",
        fontname="Helvetica", fontsize=11, fontcolor="#222222"];
  edge [color="#8899AA"];
  raw  [label="Raw data\\nLFD_A02_5999_f.txt\\n11,231 rows"];
  etl  [label="ETL (Python, pandas)\\nclean, enrich, validate"];
  dw   [label="Data warehouse\\nSQLite star schema"];
  agg  [label="OLAP layer\\nSQL queries +\\nsummary tables"];
  app  [label="Streamlit app\\nfilters, charts, map"];
  raw -> etl -> dw -> agg -> app;
}""")

left, right = st.columns([3, 2])
with left:
    st.subheader("Star schema")
    st.graphviz_chart("""
    digraph S {
      bgcolor="transparent";
      node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=10, fontcolor="#222222"];
      edge [color="#8899AA"];
      fact [fillcolor="#FBE3D6", color="#CC7744", label="Fact_Fire\\n(1 row = 1 fire)\\n\\narea_ha\\ndetection_delay_days\\nlatitude / longitude\\nsize_category"];
      t [fillcolor="#EEF2F7", color="#8899AA", label="Dim_Time\\nyear, season,\\nmonth, decade"];
      l [fillcolor="#EEF2F7", color="#8899AA", label="Dim_Location\\nprovince, region,\\nlocation type"];
      c [fillcolor="#EEF2F7", color="#8899AA", label="Dim_Cause\\ncause, cause group"];
      e [fillcolor="#EEF2F7", color="#8899AA", label="Dim_Ecology\\necozone (named),\\necoregion, ecodistrict"];
      t -> fact; l -> fact; c -> fact; e -> fact;
    }""")
with right:
    st.subheader("Questions it answers")
    st.markdown(
        "- Which cause burns the most area?\n"
        "- How did fire activity change by decade?\n"
        "- Which provinces and regions are hit hardest?\n"
        "- How long does it take to detect a fire?\n"
        "- When (season, month) do large fires happen?")
    st.subheader("OLAP operations")
    st.markdown("Roll-up, drill-down, slice, dice and pivot. See the **Dashboard** and **OLAP queries** pages; **Insights** adds the largest fires and a trend analysis.")

# --------------------------------------------------------------------- limits
st.header("Dataset and limits")
st.markdown(
    "- Covers **1959-1999** only and **fires over 200 ha**, so it says nothing about small fires "
    "or recent years.\n"
    "- Detection delay is known for only about half of the fires (see **Data quality**).\n"
    "- National parks are kept as their own locations and tagged with a location type.\n"
    "- Climate data is an optional second source and is not loaded by default.\n"
    "- Source: Canadian Large Fire Database (Natural Resources Canada).")

st.header("Team")
st.table([{"Role": r, "Responsibility": d, "Member": m} for r, d, m in TEAM])
