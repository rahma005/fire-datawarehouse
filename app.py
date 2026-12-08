"""Canadian Large Fires Data Warehouse - entry point.

Run locally:  streamlit run app.py
"""
import streamlit as st

st.set_page_config(page_title="Canada Fires Data Warehouse", page_icon="🔥", layout="wide")

pages = [
    st.Page("views/home.py", title="Project", icon="🏠", default=True),
    st.Page("views/dashboard.py", title="Dashboard", icon="📊"),
    st.Page("views/olap_queries.py", title="OLAP queries", icon="🧊"),
    st.Page("views/insights.py", title="Insights", icon="💡"),
    st.Page("views/data_quality.py", title="Data quality", icon="✅"),
    st.Page("views/documentation.py", title="Documentation", icon="📚"),
]
st.navigation(pages).run()
