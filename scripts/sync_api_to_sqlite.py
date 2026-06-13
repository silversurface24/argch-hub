#!/usr/bin/env python3
"""Sync AGX9 GX11 Cloudflare Worker API into SQLite for Superset."""

from __future__ import annotations

import json
import logging
import os
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import contextmanager
from datetime import datetime, timezone
from functools import wraps
from typing import Any

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('/tmp/agx9_sync.log')
    ]
)
logger = logging.getLogger(__name__)

# Optional biologist companion
try:
    from biologist import generate_field_note, persist_field_note
    BIOLOGIST = True
except ImportError:
    BIOLOGIST = False

API_BASE = os.environ.get(
    "AGX9_API_BASE",
    "https://ndvi-map-worker.silversurfacebkk.workers.dev",
).rstrip("/")
DB_PATH = os.environ.get(
    "AGX9_DB_PATH",
    os.path.join(os.path.dirname(__file__), "..", "data", "agx9.db"),
)
TIMEOUT = int(os.environ.get("AGX9_API_TIMEOUT", "60"))
MAX_WORKERS = int(os.environ.get("AGX9_MAX_WORKERS", "10"))
RETRY_ATTEMPTS = int(os.environ.get("AGX9_RETRY_ATTEMPTS", "3"))
LINE_TOKEN = os.environ.get("AGX9_LINE_TOKEN", "")


def line_notify(message: str) -> bool:
    """Send LINE notification if token configured."""
    if not LINE_TOKEN:
        return False
    try:
        url = "https://api.line.me/v2/bot/message/push"
        data = json.dumps({"to": "U0123456789", "messages": [{"type": "text", "text": message}]}).encode()
        req = urllib.request.Request(
            url, data=data,
            headers={"Authorization": f"Bearer {LINE_TOKEN}", "Content-Type": "application/json"},
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status == 200
    except Exception:
        return False


def retry(max_attempts: int = 3, backoff: float = 1.0):
    def decorator(func: Any) -> Any:
        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            for attempt in range(max_attempts):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    if attempt == max_attempts - 1:
                        raise
                    time.sleep(backoff * (2**attempt))
            return None
        return wrapper
    return decorator


@retry(max_attempts=3, backoff=1.0)
def fetch_json(path: str) -> Any:
    url = f"{API_BASE}{path}"
    logger.debug(f"Fetching {url}")
    req = urllib.request.Request(
        url,
        headers={"Accept": "application/json", "User-Agent": "AGX9-GX11/1.0"}
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        data = json.loads(resp.read().decode())
        logger.debug(f"Successfully fetched {path}")
        return data


def ndvi_health(value: float | None) -> str:
    if value is None:
        return "unknown"
    if value >= 0.6:
        return "excellent"
    if value >= 0.4:
        return "good"
    if value >= 0.2:
        return "fair"
    return "poor"


@contextmanager
def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA cache_size=-64000")
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        PRAGMA journal_mode=WAL;

        CREATE TABLE IF NOT EXISTS sync_meta (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS plantations (
            id INTEGER PRIMARY KEY,
            name TEXT,
            lat REAL,
            lon REAL,
            area_ha REAL,
            crop_type TEXT,
            ndvi_health TEXT,
            notes TEXT,
            ndvi REAL,
            ndvi_date TEXT,
            ndvi_tile TEXT,
            synced_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS sensors (
            id INTEGER PRIMARY KEY,
            name TEXT,
            lat REAL,
            lon REAL,
            type TEXT,
            soil_moisture REAL,
            temperature REAL,
            humidity REAL,
            ph REAL,
            nitrogen REAL,
            phosphorus REAL,
            potassium REAL,
            battery REAL,
            synced_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS trucks (
            id INTEGER PRIMARY KEY,
            name TEXT,
            driver TEXT,
            route_name TEXT,
            status TEXT,
            lat REAL,
            lon REAL,
            speed REAL,
            fuel REAL,
            heading REAL,
            last_updated TEXT,
            synced_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS truck_stops (
            id INTEGER PRIMARY KEY,
            truck_id INTEGER NOT NULL,
            stop_name TEXT,
            stop_order INTEGER,
            lat REAL,
            lon REAL,
            status TEXT,
            synced_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS carbon_credits (
            id INTEGER PRIMARY KEY,
            certificate_id TEXT,
            project_name TEXT,
            lat REAL,
            lon REAL,
            area_ha REAL,
            credits REAL,
            price_per_credit REAL,
            status TEXT,
            verified_at TEXT,
            total_value REAL,
            synced_at TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_truck_stops_truck_id ON truck_stops(truck_id);
        CREATE INDEX IF NOT EXISTS idx_plantations_ndvi_health ON plantations(ndvi_health);
        CREATE INDEX IF NOT EXISTS idx_sensors_type ON sensors(type);
        CREATE INDEX IF NOT EXISTS idx_carbon_credits_status ON carbon_credits(status);

        CREATE VIEW IF NOT EXISTS v_fleet_summary AS
        SELECT
            COUNT(*) AS truck_count,
            SUM(CASE WHEN status = 'active' THEN 1 ELSE 0 END) AS active_trucks,
            ROUND(AVG(fuel), 1) AS avg_fuel_pct,
            ROUND(AVG(speed), 1) AS avg_speed_kmh
        FROM trucks;

        CREATE VIEW IF NOT EXISTS v_plantation_ndvi AS
        SELECT
            id,
            name,
            crop_type,
            area_ha,
            ndvi,
            ndvi_health,
            ndvi_date,
            lat,
            lon
        FROM plantations;

        CREATE VIEW IF NOT EXISTS v_sensor_health AS
        SELECT
            id,
            name,
            type,
            battery,
            soil_moisture,
            temperature,
            humidity,
            lat,
            lon,
            CASE
                WHEN battery < 20 THEN 'critical'
                WHEN battery < 50 THEN 'warning'
                ELSE 'healthy'
            END AS battery_status
        FROM sensors;

        CREATE VIEW IF NOT EXISTS v_carbon_portfolio AS
        SELECT
            id,
            certificate_id,
            project_name,
            credits,
            price_per_credit,
            total_value,
            status,
            verified_at,
            lat,
            lon
        FROM carbon_credits;
        """)


def fetch_ndvi_for_plantation(p: dict[str, Any]) -> dict[str, Any]:
    row = dict(p)
    if row.get("lat") is not None and row.get("lon") is not None:
        try:
            ndvi = fetch_json(
                f"/api/ndvi/plantation?lat={row['lat']}&lon={row['lon']}"
            )
            row["ndvi"] = ndvi.get("ndvi")
            row["ndvi_date"] = ndvi.get("datetime")
            row["ndvi_tile"] = ndvi.get("tile_id")
        except (urllib.error.URLError, json.JSONDecodeError, KeyError):
            notes = row.get("notes") or ""
            match = re.search(r"NDVI\s*([\d.]+)", notes, re.I)
            row["ndvi"] = float(match.group(1)) if match else None
    row["ndvi_health"] = ndvi_health(row.get("ndvi"))
    return row


def sync(conn: sqlite3.Connection) -> dict[str, int]:
    logger.info("Starting sync from API")
    start_time = time.time()
    now = datetime.now(timezone.utc).isoformat()
    counts: dict[str, int] = {}

    plantations = fetch_json("/api/plantations")
    logger.info(f"Fetched {len(plantations)} plantations")
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        enriched = list(executor.map(fetch_ndvi_for_plantation, plantations))

    conn.executemany(
        """
        INSERT INTO plantations (
            id, name, lat, lon, area_ha, crop_type, ndvi_health, notes,
            ndvi, ndvi_date, ndvi_tile, synced_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            name = excluded.name,
            lat = excluded.lat,
            lon = excluded.lon,
            area_ha = excluded.area_ha,
            crop_type = excluded.crop_type,
            ndvi_health = excluded.ndvi_health,
            notes = excluded.notes,
            ndvi = excluded.ndvi,
            ndvi_date = excluded.ndvi_date,
            ndvi_tile = excluded.ndvi_tile,
            synced_at = excluded.synced_at
        """,
        [
            (
                p["id"],
                p.get("name"),
                p.get("lat"),
                p.get("lon"),
                p.get("area_ha"),
                p.get("crop_type"),
                p.get("ndvi_health"),
                p.get("notes"),
                p.get("ndvi"),
                p.get("ndvi_date"),
                p.get("ndvi_tile"),
                now,
            )
            for p in enriched
        ],
    )
    counts["plantations"] = len(enriched)
    logger.info(f"Synced {len(enriched)} plantations")

    sensors = fetch_json("/api/sensors")
    logger.info(f"Fetched {len(sensors)} sensors")
    conn.executemany(
        """
        INSERT INTO sensors (
            id, name, lat, lon, type, soil_moisture, temperature, humidity,
            ph, nitrogen, phosphorus, potassium, battery, synced_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            name = excluded.name,
            lat = excluded.lat,
            lon = excluded.lon,
            type = excluded.type,
            soil_moisture = excluded.soil_moisture,
            temperature = excluded.temperature,
            humidity = excluded.humidity,
            ph = excluded.ph,
            nitrogen = excluded.nitrogen,
            phosphorus = excluded.phosphorus,
            potassium = excluded.potassium,
            battery = excluded.battery,
            synced_at = excluded.synced_at
        """,
        [
            (
                s["id"],
                s.get("name"),
                s.get("lat"),
                s.get("lon"),
                s.get("type"),
                s.get("soil_moisture"),
                s.get("temperature"),
                s.get("humidity"),
                s.get("ph"),
                s.get("nitrogen"),
                s.get("phosphorus"),
                s.get("potassium"),
                s.get("battery"),
                now,
            )
            for s in sensors
        ],
    )
    counts["sensors"] = len(sensors)
    logger.info(f"Synced {len(sensors)} sensors")

    trucks = fetch_json("/api/trucks")
    logger.info(f"Fetched {len(trucks)} trucks")
    stop_rows: list[tuple[Any, ...]] = []
    for t in trucks:
        detail = fetch_json(f"/api/trucks/{t['id']}")
        conn.execute(
            """
            INSERT INTO trucks (
                id, name, driver, route_name, status, lat, lon, speed, fuel,
                heading, last_updated, synced_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                name = excluded.name,
                driver = excluded.driver,
                route_name = excluded.route_name,
                status = excluded.status,
                lat = excluded.lat,
                lon = excluded.lon,
                speed = excluded.speed,
                fuel = excluded.fuel,
                heading = excluded.heading,
                last_updated = excluded.last_updated,
                synced_at = excluded.synced_at
            """,
            (
                t["id"],
                t.get("name"),
                t.get("driver"),
                t.get("route_name"),
                t.get("status"),
                t.get("lat"),
                t.get("lon"),
                t.get("speed"),
                t.get("fuel"),
                t.get("heading"),
                t.get("last_updated"),
                now,
            ),
        )
        for stop in detail.get("stops") or []:
            stop_rows.append(
                (
                    stop["id"],
                    stop.get("truck_id", t["id"]),
                    stop.get("stop_name"),
                    stop.get("stop_order"),
                    stop.get("lat"),
                    stop.get("lon"),
                    stop.get("status"),
                    now,
                )
            )
    conn.executemany(
        """
        INSERT INTO truck_stops (
            id, truck_id, stop_name, stop_order, lat, lon, status, synced_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            truck_id = excluded.truck_id,
            stop_name = excluded.stop_name,
            stop_order = excluded.stop_order,
            lat = excluded.lat,
            lon = excluded.lon,
            status = excluded.status,
            synced_at = excluded.synced_at
        """,
        stop_rows,
    )
    counts["trucks"] = len(trucks)
    counts["truck_stops"] = len(stop_rows)
    logger.info(f"Synced {len(trucks)} trucks and {len(stop_rows)} truck stops")

    credits = fetch_json("/api/carbon-credits")
    logger.info(f"Fetched {len(credits)} carbon credits")
    conn.executemany(
        """
        INSERT INTO carbon_credits (
            id, certificate_id, project_name, lat, lon, area_ha, credits,
            price_per_credit, status, verified_at, total_value, synced_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            certificate_id = excluded.certificate_id,
            project_name = excluded.project_name,
            lat = excluded.lat,
            lon = excluded.lon,
            area_ha = excluded.area_ha,
            credits = excluded.credits,
            price_per_credit = excluded.price_per_credit,
            status = excluded.status,
            verified_at = excluded.verified_at,
            total_value = excluded.total_value,
            synced_at = excluded.synced_at
        """,
        [
            (
                c["id"],
                c.get("certificate_id"),
                c.get("project_name"),
                c.get("lat"),
                c.get("lon"),
                c.get("area_ha"),
                c.get("credits"),
                c.get("price_per_credit"),
                c.get("status"),
                c.get("verified_at"),
                (c.get("credits") or 0) * (c.get("price_per_credit") or 0),
                now,
            )
            for c in credits
        ],
    )
    counts["carbon_credits"] = len(credits)
    logger.info(f"Synced {len(credits)} carbon credits")

    conn.execute(
        "INSERT OR REPLACE INTO sync_meta (key, value) VALUES (?, ?)",
        ("last_sync", now),
    )
    conn.execute(
        "INSERT OR REPLACE INTO sync_meta (key, value) VALUES (?, ?)",
        ("api_base", API_BASE),
    )
    
    elapsed = time.time() - start_time
    logger.info(f"Sync completed in {elapsed:.2f}s: {counts}")
    return counts


def main() -> int:
    logger.info("AGX9 Sync starting")
    db_path = os.path.abspath(DB_PATH)
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    
    try:
        with get_connection() as conn:
            init_schema(conn)
            counts = sync(conn)

        if BIOLOGIST:
            from biologist import generate_field_note, persist_field_note
            logger.info("Generating biologist field notes")
            plantations = fetch_json("/api/plantations") or []
            for p in plantations:
                note = generate_field_note(p)
                persist_field_note(p["id"], note)

        msg = f"AGX9 Sync: {counts.get('plantations', 0)} plantations, {counts.get('sensors', 0)} sensors"
        line_notify(msg)

        logger.info(f"Synced to {db_path}")
        logger.info(f"Sync counts: {json.dumps(counts, indent=2)}")
        return 0
    except Exception as e:
        logger.error(f"Sync failed: {e}", exc_info=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
