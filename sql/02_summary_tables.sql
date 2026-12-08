-- Pre-aggregated tables. SQLite has no MATERIALIZED VIEW, so we store the result
-- as ordinary tables. Rebuild after every ETL run:  python etl/build_summary_tables.py
DROP TABLE IF EXISTS Agg_Year;
CREATE TABLE Agg_Year AS
SELECT t.year, COUNT(*) AS nb_fires, SUM(f.area_ha) AS total_area_ha
FROM Fact_Fire f JOIN Dim_Time t ON f.time_key = t.time_key
GROUP BY t.year;

DROP TABLE IF EXISTS Agg_Province_Decade;
CREATE TABLE Agg_Province_Decade AS
SELECT l.province_code, l.province_name, t.decade,
       COUNT(*) AS nb_fires, SUM(f.area_ha) AS total_area_ha
FROM Fact_Fire f
JOIN Dim_Location l ON f.location_key = l.location_key
JOIN Dim_Time t ON f.time_key = t.time_key
GROUP BY l.province_code, l.province_name, t.decade;

DROP TABLE IF EXISTS Agg_Cause_Season;
CREATE TABLE Agg_Cause_Season AS
SELECT c.cause_group, t.season, COUNT(*) AS nb_fires, SUM(f.area_ha) AS total_area_ha
FROM Fact_Fire f
JOIN Dim_Cause c ON f.cause_key = c.cause_key
JOIN Dim_Time t ON f.time_key = t.time_key
GROUP BY c.cause_group, t.season;
