"""Parser for sql/olap/olap_queries.sql (no Streamlit dependency, so tests can use it)."""
import re


def parse_named_queries(text: str) -> list[dict]:
    """Each query starts with '-- name: <id>' followed by optional
    '-- title:', '-- description:' and '-- chart: <x_col>,<y_col>' lines."""
    queries = []
    for block in re.split(r"(?m)^-- name:\s*", text)[1:]:
        lines = block.splitlines()
        q = {"name": lines[0].strip(), "title": lines[0].strip(), "description": "", "chart": ""}
        sql_lines = []
        for ln in lines[1:]:
            m = re.match(r"--\s*(title|description|chart):\s*(.*)", ln)
            if m and not sql_lines:
                q[m.group(1)] = m.group(2).strip()
            else:
                sql_lines.append(ln)
        q["sql"] = "\n".join(sql_lines).strip().rstrip(";")
        queries.append(q)
    return queries
