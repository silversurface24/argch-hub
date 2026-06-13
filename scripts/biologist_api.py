#!/usr/bin/env python3
"""Biologist panel API - on-demand Q&A and temporal diff."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from typing import Any

DB_PATH = "data/agx9.db"

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def get_field_note(plantation_id: int) -> dict[str, Any] | None:
    conn = get_db_connection()
    try:
        row = conn.execute(
            "SELECT * FROM biologist_notes WHERE plantation_id = ?", (plantation_id,)
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()

def get_plantation(plantation_id: int) -> dict[str, Any] | None:
    conn = get_db_connection()
    try:
        row = conn.execute(
            "SELECT * FROM plantations WHERE id = ?", (plantation_id,)
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()

def get_prev_note(plantation_id: int) -> dict[str, Any] | None:
    conn = get_db_connection()
    try:
        rows = conn.execute(
            "SELECT generation_ts FROM biologist_notes WHERE plantation_id = ? ORDER BY generation_ts DESC LIMIT 2",
            (plantation_id,),
        ).fetchall()
        if len(rows) < 2:
            return None
        prev_ts = rows[1]["generation_ts"]
        return conn.execute(
            "SELECT * FROM biologist_notes WHERE plantation_id = ? AND generation_ts = ?",
            (plantation_id, prev_ts),
        ).fetchone()
    finally:
        conn.close()

def biologist_diff(plantation_id: int) -> dict[str, Any]:
    current = get_field_note(plantation_id)
    previous = get_prev_note(plantation_id)
    
    result = {
        "plantation_id": plantation_id,
        "current": dict(current) if current else None,
        "previous": dict(previous) if previous else None,
        "delta": None,
        "has_history": previous is not None,
    }
    
    if current and previous:
        changes = []
        for key in ["note", "stress_signals", "phenology", "soil_connectivity"]:
            if key in current and key in previous:
                if current[key] != previous[key]:
                    changes.append({
                        "field": key,
                        "previous": previous[key][:100] + "..." if len(previous[key]) > 100 else previous[key],
                        "current": current[key][:100] + "..." if len(current[key]) > 100 else current[key],
                    })
        result["delta"] = changes
    
    return result
