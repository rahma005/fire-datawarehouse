"""Shows every query of sql/olap/olap_queries.sql with its SQL, result and chart."""
import plotly.express as px
import streamlit as st

from lib.db import OLAP_SQL, load_named_queries, run_query

st.title("OLAP queries")
st.caption(f"Read live from `{OLAP_SQL.relative_to(OLAP_SQL.parents[2])}`. "
           "Add a query to that file and it appears here.")

queries = load_named_queries()
groups = {
    "KPIs": [q for q in queries if q["name"].startswith("kpi")],
    "OLAP operations": [q for q in queries if q["name"].split("_")[0] in
                        ("rollup", "drilldown", "slice", "dice")],
    "Business questions": [q for q in queries if q["name"].startswith("q")],
}

tabs = st.tabs(list(groups))
for tab, (label, items) in zip(tabs, groups.items()):
    with tab:
        for q in items:
            st.subheader(q["title"])
            if q["description"]:
                st.write(q["description"])
            try:
                df = run_query(q["sql"])
            except Exception as exc:  # noqa: BLE001
                st.error(f"Query failed: {exc}")
                continue
            col_table, col_chart = st.columns([3, 2]) if q["chart"] else (st.container(), None)
            with col_table:
                st.dataframe(df, hide_index=True, width="stretch")
            if q["chart"] and col_chart is not None:
                x, y = [c.strip() for c in q["chart"].split(",")]
                with col_chart:
                    color = "decade" if "decade" in df.columns and x != "decade" else None
                    st.plotly_chart(px.bar(df, x=x, y=y, color=color, barmode="group"),
                                    width="stretch")
            with st.expander("Show SQL"):
                st.code(q["sql"] + ";", language="sql")
            st.divider()
