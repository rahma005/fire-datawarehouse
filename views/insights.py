"""Extra analysis: largest fires, burned-area trend, optional climate link."""
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from lib.db import run_query

st.title("Insights")
tab_top, tab_trend, tab_climate = st.tabs(["Largest fires", "Trend", "Climate link"])

# ------------------------------------------------------------------ largest fires
with tab_top:
    areas = run_query("SELECT area_ha FROM Fact_Fire ORDER BY area_ha DESC")["area_ha"]
    top1 = areas.head(max(1, round(len(areas) * 0.01)))
    st.metric("Share of all burned area caused by the largest 1% of fires",
              f"{100 * top1.sum() / areas.sum():.0f}%", f"{len(top1):,} fires out of {len(areas):,}",
              delta_color="off")
    st.caption("A few huge fires account for a large part of the damage: the distribution is heavily skewed.")

    n = st.slider("Number of fires to list", 5, 50, 10)
    top = run_query("""
        SELECT f.fire_id_source AS fire_id, t.year, l.province_name AS province,
               e.ecozone_name AS ecozone, c.cause_label AS cause, f.area_ha
        FROM Fact_Fire f
        JOIN Dim_Time t USING (time_key) JOIN Dim_Location l USING (location_key)
        JOIN Dim_Ecology e USING (ecology_key) JOIN Dim_Cause c USING (cause_key)
        ORDER BY f.area_ha DESC LIMIT ?""", (n,))
    top.insert(0, "rank", range(1, len(top) + 1))
    st.dataframe(top, hide_index=True, width="stretch",
                 column_config={"area_ha": st.column_config.NumberColumn("Area (ha)", format="%,.0f"),
                                "year": st.column_config.NumberColumn("Year", format="%d")})

# ------------------------------------------------------------------------- trend
with tab_trend:
    yearly = run_query("SELECT year, nb_fires, total_area_ha FROM Agg_Year ORDER BY year")
    c1, c2 = st.columns(2)
    measure = c1.radio("Measure", ["total_area_ha", "nb_fires"], horizontal=True,
                       format_func=lambda x: "Area burned (ha)" if x == "total_area_ha" else "Number of fires")
    log_y = c2.checkbox("Log scale", value=False, help="Useful because a few years dominate the area")

    x, y = yearly["year"].to_numpy(float), yearly[measure].to_numpy(float)
    slope, intercept = np.polyfit(x, y, 1)
    fit = slope * x + intercept
    r2 = 1 - ((y - fit) ** 2).sum() / ((y - y.mean()) ** 2).sum()
    yearly["5-year average"] = yearly[measure].rolling(5, center=True).mean()

    fig = go.Figure()
    fig.add_bar(x=yearly["year"], y=yearly[measure], name="Yearly value")
    fig.add_scatter(x=yearly["year"], y=yearly["5-year average"], name="5-year average", mode="lines")
    fig.add_scatter(x=yearly["year"], y=fit, name="Linear trend", mode="lines", line=dict(dash="dash"))
    fig.update_layout(margin=dict(t=20), yaxis_title=None, xaxis_title="Year",
                      yaxis_type="log" if log_y else "linear", legend=dict(orientation="h"))
    st.plotly_chart(fig, width="stretch")

    label = "hectares" if measure == "total_area_ha" else "fires"
    strength = ("weak" if r2 < 0.25 else "moderate" if r2 < 0.5 else "strong")
    st.markdown(
        f"Linear trend: **{slope * 10:+,.0f} {label} per decade** (R² = {r2:.2f}, a **{strength}** linear trend).")
    st.info(
        "Read with care: the data stops in 1999, only includes fires over 200 ha, and reporting "
        "practices changed over four decades, so a rise in the number of fires can partly reflect "
        "better recording. No forecast beyond 1999 is shown on purpose: with this much year-to-year "
        "variation a straight-line projection would not be reliable.")

# ------------------------------------------------------------------ climate link
with tab_climate:
    has_climate = not run_query("SELECT name FROM sqlite_master WHERE name = 'Dim_Climate'").empty
    if not has_climate:
        st.info("No climate data loaded yet. This tab turns on automatically once the optional "
                "`Dim_Climate` table exists.")
        st.markdown(
            "1. Download annual temperature and precipitation by province (suggested source: "
            "Environment and Climate Change Canada, *Adjusted and Homogenized Canadian Climate Data*).\n"
            "2. Save it as a CSV with the columns `province, year, mean_temp_c, total_precip_mm`.\n"
            "3. Run `python etl/add_climate_data.py climate.csv`, then `python etl/generate_docs.py`.\n"
            "4. Commit the updated `data/fires_dw.db` and push.")
    else:
        df = run_query("""
            SELECT cl.province_code, cl.year, cl.mean_temp_c, cl.total_precip_mm,
                   COALESCE(b.area, 0) AS area_ha, COALESCE(b.n, 0) AS nb_fires
            FROM Dim_Climate cl
            LEFT JOIN (SELECT l.province_code pc, t.year yr, SUM(f.area_ha) area, COUNT(*) n
                       FROM Fact_Fire f JOIN Dim_Location l USING (location_key)
                       JOIN Dim_Time t USING (time_key) GROUP BY 1, 2) b
              ON b.pc = cl.province_code AND b.yr = cl.year""")
        provs = st.multiselect("Provinces", sorted(df["province_code"].unique()),
                               default=sorted(df["province_code"].unique()))
        df = df[df["province_code"].isin(provs)]
        xvar = st.radio("Climate variable", ["mean_temp_c", "total_precip_mm"], horizontal=True,
                        format_func=lambda v: "Mean temperature (C)" if v == "mean_temp_c" else "Precipitation (mm)")
        d = df.dropna(subset=[xvar])
        if len(d) < 5:
            st.warning("Not enough province-years for this selection.")
        else:
            st.plotly_chart(px.scatter(d, x=xvar, y="area_ha", color="province_code",
                                       hover_data=["year", "nb_fires"]), width="stretch")
            rho = d[xvar].corr(d["area_ha"], method="spearman")
            st.markdown(f"Spearman correlation with burned area: **{rho:.2f}** over {len(d):,} province-years.")
            st.caption("A province-year with no recorded fire counts as 0 ha (no fire over 200 ha). "
                       "Correlation is not causation: season-specific weather (summer drought) would be "
                       "a better predictor than annual averages.")
