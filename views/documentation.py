"""Documentation page: data dictionary, ER diagram, pipeline, sources and limits."""
import streamlit as st

from lib.dictionary import TABLE_DESCRIPTIONS, data_dictionary

st.title("Documentation")
tab_dict, tab_er, tab_pipe, tab_src = st.tabs(["Data dictionary", "ER diagram", "Pipeline", "Sources and limits"])

with tab_dict:
    dd = data_dictionary()
    table = st.selectbox("Table", dd["table"].unique())
    st.write(TABLE_DESCRIPTIONS.get(table, ""))
    st.dataframe(dd[dd["table"] == table].drop(columns="table"), hide_index=True, width="stretch")
    st.download_button("Download full dictionary (CSV)", dd.to_csv(index=False).encode(),
                       "data_dictionary.csv", "text/csv")

with tab_er:
    st.graphviz_chart("""
    digraph ER {
      bgcolor="transparent"; rankdir=LR;
      node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=10, fontcolor="#222222"];
      edge [color="#8899AA", arrowhead=crow, dir=back];
      fact [fillcolor="#FBE3D6", color="#CC7744", label="Fact_Fire\\n\\nfire_key (PK)\\ntime_key (FK)\\nlocation_key (FK)\\necology_key (FK)\\ncause_key (FK)\\narea_ha\\ndetection_delay_days\\nlatitude, longitude\\nsize_category"];
      t [fillcolor="#EEF2F7", color="#8899AA", label="Dim_Time\\n\\ntime_key (PK)\\nyear, month, day\\nseason, decade"];
      l [fillcolor="#EEF2F7", color="#8899AA", label="Dim_Location\\n\\nlocation_key (PK)\\nprovince_code/name\\nregion, zone\\nlocation_type"];
      e [fillcolor="#EEF2F7", color="#8899AA", label="Dim_Ecology\\n\\necology_key (PK)\\necozone, ecozone_name\\necoregion, ecodistrict"];
      c [fillcolor="#EEF2F7", color="#8899AA", label="Dim_Cause\\n\\ncause_key (PK)\\ncause_code/label\\ncause_group"];
      t -> fact; l -> fact; e -> fact; c -> fact;
    }""")
    st.caption("One fact row per fire; each dimension joins on its surrogate key. "
               "Also in `docs/er_diagram.md` as a Mermaid diagram that GitHub renders.")

with tab_pipe:
    st.markdown("""
**Rebuild everything:** `python etl/run_pipeline.py`

| Step | Script | What it does |
|---|---|---|
| 1 | `etl/etl_fires.py` | Reads the raw file, cleans it, builds the star schema in `data/fires_dw.db` |
| 2 | `etl/enrich_dimensions.py` | Adds ecozone names, location type and region labels |
| 3 | `etl/build_summary_tables.py` | Builds the pre-aggregated `Agg_*` tables |
| 4 | `etl/generate_docs.py` | Regenerates the data dictionary and ER diagram |
| optional | `etl/add_climate_data.py` | Loads climate by province and year (second source) |

**Tests:** `pytest -q` checks row counts against the source, key integrity, value ranges, the ecozone
mapping, the summary tables, every OLAP query and that each app page runs. GitHub Actions runs it on every Pull Request.
""")

with tab_src:
    st.markdown("""
**Fire data:** Canadian Large Fire Database (fires over 200 ha, 1959-1999), Canadian Forest Service,
Natural Resources Canada. Check the dataset's own documentation for the exact citation and licence.

**Ecozone names:** National Ecological Framework for Canada (Ecological Stratification Working Group, 1995),
15 terrestrial ecozones. The code-to-name mapping was cross-checked against the provinces where each ecozone occurs.

**Limits**
- Only fires over 200 ha and only 1959-1999.
- Detection delay is missing for about half of the fires.
- Region and zone codes come from the source without a lookup table.
- No climate data until the optional second source is loaded.
""")
