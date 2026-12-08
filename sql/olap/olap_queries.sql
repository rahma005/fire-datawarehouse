-- =====================================================================
-- OLAP and KPI queries (SQLite dialect)
-- Based on the team's "final olap.sql". Changes made so it runs on SQLite:
--   * ROLLUP replaced by UNION ALL (SQLite has no ROLLUP / CUBE)
--   * Slice fixed: 'Lightning' is a cause_label, not a cause_group
--   * Hierarchy fixed: a region belongs to a province (province -> region)
--   * Materialized views moved to sql/02_summary_tables.sql
-- The Streamlit page "OLAP queries" reads this file automatically:
-- keep the "-- name:" header format when adding a query.
-- =====================================================================

-- name: kpi_overview
-- title: KPI 1 - Overall totals
-- description: Number of fires, total and average burned area.
SELECT COUNT(*)                  AS total_fires,
       SUM(area_ha)              AS total_area_ha,
       ROUND(AVG(area_ha), 2)    AS avg_area_ha
FROM Fact_Fire;

-- name: kpi_by_cause_group
-- title: KPI 2 - Fires and burned area by cause group
-- description: Share of fires and of burned area for Natural, Human and Unknown causes.
-- chart: cause_group,pct_area
SELECT c.cause_group,
       COUNT(*)                                                                   AS nb_fires,
       SUM(f.area_ha)                                                             AS total_area_ha,
       ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM Fact_Fire), 2)              AS pct_fires,
       ROUND(100.0 * SUM(f.area_ha) / (SELECT SUM(area_ha) FROM Fact_Fire), 2)    AS pct_area
FROM Fact_Fire f
JOIN Dim_Cause c ON f.cause_key = c.cause_key
GROUP BY c.cause_group
ORDER BY nb_fires DESC;

-- name: kpi_detection_coverage
-- title: KPI 3 - Detection delay coverage
-- description: How many fires have a usable detection delay (data-quality KPI).
SELECT COUNT(*)                                                        AS total_fires,
       COUNT(detection_delay_days)                                     AS with_delay,
       ROUND(100.0 * COUNT(detection_delay_days) / COUNT(*), 2)        AS coverage_pct,
       ROUND(AVG(detection_delay_days), 2)                             AS avg_delay_days
FROM Fact_Fire;

-- name: rollup_decade
-- title: Roll-up - Year to decade
-- description: Aggregate fires up the time hierarchy (year -> decade).
-- chart: decade,total_area_ha
SELECT t.decade, COUNT(*) AS nb_fires, SUM(f.area_ha) AS total_area_ha
FROM Fact_Fire f
JOIN Dim_Time t ON f.time_key = t.time_key
GROUP BY t.decade
ORDER BY t.decade;

-- name: drilldown_province_region
-- title: Drill-down - Province to region (with subtotals)
-- description: Province subtotal rows come first, then their regions. UNION ALL replaces ROLLUP.
SELECT province, region, nb_fires, total_area_ha
FROM (
    SELECT l.province_name AS province, l.region AS region,
           COUNT(*) AS nb_fires, SUM(f.area_ha) AS total_area_ha, 1 AS lvl
    FROM Fact_Fire f JOIN Dim_Location l ON f.location_key = l.location_key
    GROUP BY l.province_name, l.region
    UNION ALL
    SELECT l.province_name, '(all regions)',
           COUNT(*), SUM(f.area_ha), 0
    FROM Fact_Fire f JOIN Dim_Location l ON f.location_key = l.location_key
    GROUP BY l.province_name
    UNION ALL
    SELECT '(all provinces)', '', COUNT(*), SUM(f.area_ha), -1
    FROM Fact_Fire f
)
ORDER BY CASE WHEN province = '(all provinces)' THEN 0 ELSE 1 END, province, lvl, region;

-- name: slice_lightning
-- title: Slice - Cause = Lightning
-- description: Fix one dimension (cause) and look at the measures.
SELECT COUNT(*) AS nb_fires, SUM(f.area_ha) AS total_area_ha
FROM Fact_Fire f
JOIN Dim_Cause c ON f.cause_key = c.cause_key
WHERE c.cause_label = 'Lightning';

-- name: dice_ab_bc_sk
-- title: Dice - AB, BC, SK, 1980s-1990s, summer
-- description: Filter several dimensions at once (province, decade, season).
-- chart: province_code,total_area_ha
SELECT l.province_code, t.decade, COUNT(*) AS nb_fires, SUM(f.area_ha) AS total_area_ha
FROM Fact_Fire f
JOIN Dim_Location l ON f.location_key = l.location_key
JOIN Dim_Time t ON f.time_key = t.time_key
WHERE l.province_code IN ('AB', 'BC', 'SK')
  AND t.decade IN ('1980s', '1990s')
  AND t.season = 'Summer'
GROUP BY l.province_code, t.decade
ORDER BY l.province_code, t.decade;

-- name: q1_most_dangerous_cause
-- title: Q1 - Which cause burns the most area?
-- description: Burned area and its share by cause group.
-- chart: cause_group,total_area_ha
SELECT c.cause_group, SUM(f.area_ha) AS total_area_ha,
       ROUND(100.0 * SUM(f.area_ha) / (SELECT SUM(area_ha) FROM Fact_Fire), 2) AS pct_area
FROM Fact_Fire f
JOIN Dim_Cause c ON f.cause_key = c.cause_key
GROUP BY c.cause_group
ORDER BY total_area_ha DESC;

-- name: q2_detection_delay_province
-- title: Q2 - Detection delay by province
-- description: Average days between ignition and detection (only fires with a known delay).
-- chart: province_code,avg_delay_days
SELECT l.province_code, COUNT(f.detection_delay_days) AS nb_with_delay,
       ROUND(AVG(f.detection_delay_days), 2) AS avg_delay_days
FROM Fact_Fire f
JOIN Dim_Location l ON f.location_key = l.location_key
WHERE f.detection_delay_days IS NOT NULL
GROUP BY l.province_code
ORDER BY avg_delay_days DESC;

-- name: q3_area_by_ecozone
-- title: Q3 - Which ecozones burn the most?
-- description: Burned area and number of fires per ecozone (official ecozone names).
-- chart: ecozone,total_area_ha
SELECT e.ecozone_name AS ecozone, COUNT(*) AS nb_fires, SUM(f.area_ha) AS total_area_ha,
       ROUND(100.0 * SUM(f.area_ha) / (SELECT SUM(area_ha) FROM Fact_Fire), 2) AS pct_area
FROM Fact_Fire f
JOIN Dim_Ecology e ON f.ecology_key = e.ecology_key
GROUP BY e.ecozone_name
ORDER BY total_area_ha DESC;
