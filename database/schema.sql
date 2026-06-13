-- AGX9 NDVI Database Schema
-- Database 1: agx9-ndvi-main

CREATE TABLE plantations (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    lat REAL,
    lon REAL,
    area_ha REAL,
    crop_type TEXT,
    ndvi_health TEXT,
    notes TEXT,
    ndvi REAL,
    ndvi_date TEXT,
    ndvi_tile TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE ndvi_predictions (
    plantation_id INTEGER PRIMARY KEY,
    predicted_ndvi REAL,
    confidence REAL,
    model_version TEXT,
    predicted_at TEXT,
    FOREIGN KEY (plantation_id) REFERENCES plantations(id)
);

CREATE TABLE sensor_readings (
    id INTEGER PRIMARY KEY,
    sensor_id INTEGER,
    timestamp TEXT,
    soil_moisture REAL,
    temperature REAL,
    humidity REAL,
    ph REAL,
    nitrogen REAL,
    phosphorus REAL,
    potassium REAL,
    battery REAL
);

CREATE VIEW v_plantation_health AS
SELECT 
    id, name, crop_type, area_ha,
    ndvi, ndvi_health,
    CASE 
        WHEN ndvi >= 0.6 THEN 'excellent'
        WHEN ndvi >= 0.4 THEN 'good'
        WHEN ndvi >= 0.2 THEN 'fair'
        ELSE 'poor'
    END as ai_health
FROM plantations;

-- Indexes for performance
CREATE INDEX idx_plantations_location ON plantations(lat, lon);
CREATE INDEX idx_plantations_ndvi ON plantations(ndvi);
CREATE INDEX idx_sensor_timestamp ON sensor_readings(timestamp);