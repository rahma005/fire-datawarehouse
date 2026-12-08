-- =====================================================================
-- Star schema for the Canadian Large Fire Database (1959-1999)
-- Grain of the fact table: ONE ROW = ONE FIRE
-- =====================================================================

DROP TABLE IF EXISTS Fact_Fire;
DROP TABLE IF EXISTS Dim_Time;
DROP TABLE IF EXISTS Dim_Location;
DROP TABLE IF EXISTS Dim_Ecology;
DROP TABLE IF EXISTS Dim_Cause;

CREATE TABLE Dim_Time (
    time_key     INTEGER PRIMARY KEY,
    full_date    TEXT,              -- NULL when the date is unknown
    year         INTEGER NOT NULL,
    month        INTEGER,           -- NULL when unknown
    month_name   TEXT NOT NULL,
    day          INTEGER,
    season       TEXT NOT NULL,     -- Winter / Spring / Summer / Autumn / Unknown
    decade       TEXT NOT NULL      -- e.g. '1960s'
);

CREATE TABLE Dim_Location (
    location_key  INTEGER PRIMARY KEY,
    province_code TEXT NOT NULL,
    province_name TEXT NOT NULL,
    region        TEXT NOT NULL,    -- 'Unknown' when missing
    zone          TEXT NOT NULL     -- INT / EXT / Unknown
);

CREATE TABLE Dim_Ecology (
    ecology_key INTEGER PRIMARY KEY,
    ecozone     INTEGER NOT NULL,   -- 0 = unknown
    ecoregion   INTEGER NOT NULL,   -- 0 = unknown
    ecodistrict INTEGER NOT NULL    -- 0 = unknown
);

CREATE TABLE Dim_Cause (
    cause_key   INTEGER PRIMARY KEY,
    cause_code  TEXT NOT NULL,
    cause_label TEXT NOT NULL,
    cause_group TEXT NOT NULL       -- Natural / Human / Unknown
);

CREATE TABLE Fact_Fire (
    fire_key            INTEGER PRIMARY KEY,   -- surrogate key
    fire_id_source      TEXT,                  -- original Id.feu (not unique!)
    time_key            INTEGER NOT NULL REFERENCES Dim_Time(time_key),
    location_key        INTEGER NOT NULL REFERENCES Dim_Location(location_key),
    ecology_key         INTEGER NOT NULL REFERENCES Dim_Ecology(ecology_key),
    cause_key           INTEGER NOT NULL REFERENCES Dim_Cause(cause_key),
    latitude            REAL,                  -- NULL when unknown
    longitude           REAL,
    area_ha             REAL NOT NULL,         -- MEASURE: area burned (hectares)
    size_category       TEXT NOT NULL,
    detect_date         TEXT,
    detection_delay_days INTEGER,              -- MEASURE: detect date - start date
    flag_location_unknown INTEGER NOT NULL,    -- 1 = lat/long were 0
    flag_date_mismatch    INTEGER NOT NULL     -- 1 = Date_debut disagrees with Annee/Mois/Jour
);

CREATE INDEX idx_fact_time     ON Fact_Fire(time_key);
CREATE INDEX idx_fact_location ON Fact_Fire(location_key);
CREATE INDEX idx_fact_ecology  ON Fact_Fire(ecology_key);
CREATE INDEX idx_fact_cause    ON Fact_Fire(cause_key);