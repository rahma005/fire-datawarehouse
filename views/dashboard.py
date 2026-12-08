"""Interactive dashboard: filters, KPIs, charts, map, OLAP explorer."""
import pandas as pd
import plotly.express as px
import streamlit as st

from lib.db import (FROM_CLAUSE, MONTH_ORDER, SEASON_ORDER, SIZE_ORDER,
                    build_where, load_options, run_query)

# Dimension label -> SQL column (used by the OLAP explorer)
DIMENSIONS = {
    "Province": "l.province_name",
    "Decade": "t.decade",
    "Year": "t.year",
    "Season": "t.season",
    "Cause group": "c.cause_group",
    "Cause": "c.cause_label",
    "Size category": "f.size_category",
    "Ecozone": "e.ecozone_name",
    "Location type": "l.location_type",
}
MEASURES = {
    "Number of fires": "COUNT(*)",
    "Total area burned (ha)": "SUM(f.area_ha)",
    "Average area per fire (ha)": "AVG(f.area_ha)",
}
# Time hierarchy for drill-down: level -> (select expr, order by)
TIME_LEVELS = {
    "Decade": ("t.decade", "t.decade"),
    "Year": ("t.year", "t.year"),
    "Season": ("t.season", None),
    "Month": ("t.month_name", None),
}

# --------------------------------------------------------------------- sidebar
opts = load_options()
st.sidebar.header("Filters (slice & dice)")
year_range = st.sidebar.slider(
    "Year range", int(opts["years"]["lo"]), int(opts["years"]["hi"]),
    (int(opts["years"]["lo"]), int(opts["years"]["hi"])))
provinces = st.sidebar.multiselect("Province", opts["provinces"], placeholder="All provinces")
causes = st.sidebar.multiselect("Cause group", opts["causes"], placeholder="All causes")
sizes = st.sidebar.multiselect("Size category", SIZE_ORDER, placeholder="All sizes")
where, params = build_where(year_range, provinces, causes, sizes)

st.title("Dashboard")
st.caption("Canadian Large Fire Database, fires over 200 ha, 1959-1999. "
           "Star schema: Fact_Fire + Dim_Time, Dim_Location, Dim_Cause, Dim_Ecology.")

# ------------------------------------------------------------------------- KPIs
kpi = run_query(f"""
    SELECT COUNT(*) AS fires, COALESCE(SUM(f.area_ha), 0) AS area,
           COALESCE(AVG(f.area_ha), 0) AS avg_area,
           AVG(f.detection_delay_days) AS avg_delay
    {FROM_CLAUSE} {where}""", params).iloc[0]

if kpi["fires"] == 0:
    st.warning("No fires match these filters. Widen the selection in the sidebar.")
    st.stop()

k1, k2, k3, k4 = st.columns(4)
k1.metric("Fires", f"{int(kpi['fires']):,}")
k2.metric("Area burned (ha)", f"{kpi['area']:,.0f}")
k3.metric("Average fire size (ha)", f"{kpi['avg_area']:,.0f}")
k4.metric("Avg detection delay (days)",
          "n/a" if pd.isna(kpi["avg_delay"]) else f"{kpi['avg_delay']:.1f}")

tab_over, tab_map, tab_olap, tab_data = st.tabs(
    ["Overview", "Map", "OLAP explorer", "Data & SQL"])

# --------------------------------------------------------------------- overview
with tab_over:
    c1, c2 = st.columns([3, 2])

    with c1:
        level = st.radio("Time level (drill-down)", list(TIME_LEVELS), horizontal=True, index=1)
        expr, order = TIME_LEVELS[level]
        ts = run_query(f"""
            SELECT {expr} AS period, COUNT(*) AS fires, SUM(f.area_ha) AS area_ha
            {FROM_CLAUSE} {where} GROUP BY 1 {f'ORDER BY {order}' if order else ''}""", params)
        if level == "Season":
            ts["period"] = pd.Categorical(ts["period"], SEASON_ORDER, ordered=True)
            ts = ts.sort_values("period")
        elif level == "Month":
            ts["period"] = pd.Categorical(ts["period"], MONTH_ORDER, ordered=True)
            ts = ts.sort_values("period")
        measure_col = st.selectbox("Measure", ["area_ha", "fires"],
                                   format_func=lambda x: "Area burned (ha)" if x == "area_ha" else "Number of fires")
        fig = (px.line(ts, x="period", y=measure_col, markers=True) if level == "Year"
               else px.bar(ts, x="period", y=measure_col))
        fig.update_layout(xaxis_title=level, yaxis_title=None, margin=dict(t=20))
        st.plotly_chart(fig, width="stretch")

    with c2:
        st.subheader("Cause breakdown")
        cz = run_query(f"""
            SELECT c.cause_label AS cause, COUNT(*) AS fires
            {FROM_CLAUSE} {where} GROUP BY 1 ORDER BY 2 DESC""", params)
        st.plotly_chart(px.pie(cz, names="cause", values="fires", hole=0.45),
                        width="stretch")

    st.subheader("Burned area by province")
    pv = run_query(f"""
        SELECT l.province_name AS province, COUNT(*) AS fires, SUM(f.area_ha) AS area_ha
        {FROM_CLAUSE} {where} GROUP BY 1 ORDER BY 3 DESC""", params)
    st.plotly_chart(px.bar(pv, x="area_ha", y="province", orientation="h",
                           labels={"area_ha": "Area burned (ha)", "province": ""})
                    .update_yaxes(autorange="reversed"), width="stretch")

    st.subheader("Burned area by ecozone")
    ez = run_query(f"""
        SELECT e.ecozone_name AS ecozone, SUM(f.area_ha) AS area_ha
        {FROM_CLAUSE} {where} GROUP BY 1 ORDER BY 2 DESC""", params)
    st.plotly_chart(px.bar(ez, x="area_ha", y="ecozone", orientation="h",
                           labels={"area_ha": "Area burned (ha)", "ecozone": ""})
                    .update_yaxes(autorange="reversed"), width="stretch")

# -------------------------------------------------------------------------- map
with tab_map:
    pts = run_query(f"""
        SELECT f.latitude AS lat, f.longitude AS lon, f.area_ha, t.year,
               l.province_name AS province, c.cause_label AS cause
        {FROM_CLAUSE} {where} AND f.latitude IS NOT NULL AND f.longitude IS NOT NULL
        ORDER BY f.area_ha DESC LIMIT 3000""", params)
    st.caption(f"Showing the {len(pts):,} largest fires with known coordinates (max 3,000).")
    if pts.empty:
        st.info("No fires with coordinates for this selection.")
    else:
        fig = px.scatter_map(pts, lat="lat", lon="lon", size="area_ha", color="cause",
                             hover_name="province", hover_data={"year": True, "area_ha": ":,.0f",
                                                                "lat": False, "lon": False},
                             size_max=30, zoom=2.5, height=600)
        fig.update_layout(map_style="open-street-map", margin=dict(l=0, r=0, t=0, b=0))
        st.plotly_chart(fig, width="stretch")

# ------------------------------------------------------------------ OLAP explorer
with tab_olap:
    st.write("Build your own cross-tab: pick rows, columns and a measure. Totals are added (roll-up).")
    a, b, m = st.columns(3)
    row_dim = a.selectbox("Rows", list(DIMENSIONS), index=0)
    col_dim = b.selectbox("Columns", list(DIMENSIONS), index=1)
    measure = m.selectbox("Measure", list(MEASURES))
    if row_dim == col_dim:
        st.warning("Choose two different dimensions.")
    else:
        sql = f"""
            SELECT {DIMENSIONS[row_dim]} AS row_dim, {DIMENSIONS[col_dim]} AS col_dim,
                   {MEASURES[measure]} AS value
            {FROM_CLAUSE} {where} GROUP BY 1, 2"""
        cube = run_query(sql, params)
        pivot = cube.pivot_table(index="row_dim", columns="col_dim", values="value",
                                 aggfunc="sum", margins=(measure != "Average area per fire (ha)"),
                                 margins_name="Total", fill_value=0)
        pivot.index.name, pivot.columns.name = row_dim, col_dim
        st.dataframe(pivot.round(0), width="stretch")
        st.download_button("Download CSV", pivot.to_csv().encode(), "pivot.csv", "text/csv")
        with st.expander("Show SQL"):
            st.code(sql.strip(), language="sql")
            st.caption(f"Parameters: {params}")

# ------------------------------------------------------------------- data & SQL
with tab_data:
    st.subheader("Fire records (filtered)")
    rows = run_query(f"""
        SELECT f.fire_id_source AS fire_id, t.year, t.month_name AS month,
               l.province_name AS province, c.cause_label AS cause,
               f.size_category, f.area_ha, f.detection_delay_days AS delay_days
        {FROM_CLAUSE} {where} ORDER BY f.area_ha DESC LIMIT 1000""", params)
    st.dataframe(rows, width="stretch", hide_index=True)
    st.caption("Top 1,000 rows by area.")

    st.subheader("Custom SQL (read-only)")
    q = st.text_area("SELECT query", "SELECT cause_group, COUNT(*) AS n\nFROM Dim_Cause GROUP BY 1")
    if st.button("Run"):
        if not q.strip().lower().startswith("select"):
            st.error("Only SELECT queries are allowed.")
        else:
            try:
                st.dataframe(run_query(q), width="stretch")
            except Exception as exc:  # noqa: BLE001
                st.error(str(exc))
