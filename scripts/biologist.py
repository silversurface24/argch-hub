#!/usr/bin/env python3
"""Biologist companion for AGX9 dashboard."""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone
from typing import Any

DB_PATH = os.environ.get("AGX9_DB_PATH", "data/agx9.db")

STRESS_MAP = {
    "poor": (
        "Elevated photoinhibition likely. Senescence is probably cascading through canopy layers; "
        "chlorophyll degradation is reducing fPAR."
    ),
    "fair": (
        "Early stress signals present. Check for pathogen load or iron chlorosis. "
        "Lignin:N ratio is likely borderline."
    ),
    "good": (
        "Physiology appears optimal. Canopy is photosynthesizing efficiently with high fPAR, "
        "consistent with a healthy C3/C4 fixer."
    ),
    "excellent": (
        "Maximum carbon uptake state. This canopy is net-positive on total biomass; "
        "the phenological clock and LAI are in sync."
    ),
}


def ndvi_biology(ndvi: float | None, health: str) -> str:
    if ndvi is None:
        return "NDVI data unavailable; cannot assess canopy condition."
    base = STRESS_MAP.get(health, "Condition unknown.")
    return f"NDVI {ndvi:.2f} — {base}"


def soil_connectivity(area_ha: float | None, crop_type: str | None) -> str:
    if area_ha is None or not crop_type:
        return "No area or crop data."
    soils = {
        "rubber": "requires well-drained, acidic laterite — low pH tolerance, kStomatal sensitivity high in afternoon.",
        "durian": "demands deep alluvium, often found in 3-5% slope microcatchments; rootzone average 45-60 cm.",
        "palm": "needs consistent moisture, peat to loamy texture; high water holding capability hints at nutrient lockup below 50 cm.",
        "cassava": "thrives in weathered laterite with low P; watch for Al toxicity below 20 cm in clay hardpan.",
    }
    soil = soils.get(crop_type, "standard tropical plantation regime")
    return f"{area_ha} ha of {crop_type} — {soil}"


def generate_field_note(plantation: dict[str, Any]) -> str:
    parts = []
    parts.append(f"Field Note — {plantation.get('name', 'Unknown')}")
    parts.append(ndvi_biology(plantation.get("ndvi"), plantation.get("ndvi_health", "unknown")))
    parts.append(soil_connectivity(plantation.get("area_ha"), plantation.get("crop_type")))
    return "\n\n".join(parts)


def explain_map(nearest_sensor: dict[str, Any], plantation: dict[str, Any]) -> str:
    parts = []
    parts.append(f"**{plantation.get('name', 'Unknown')}**")
    parts.append(f"Crop: {plantation.get('crop_type', 'n/a')} | Area: {plantation.get('area_ha', '?')} ha")
    parts.append("")
    parts.append("**Biological Context**")
    parts.append(ndvi_biology(plantation.get("ndvi"), plantation.get("ndvi_health", "unknown")))
    parts.append("")
    parts.append("**Soil & Rootzone**")
    parts.append(soil_connectivity(plantation.get("area_ha"), plantation.get("crop_type")))
    parts.append("")
    parts.append("**Microclimate Sensor Reading**")
    if nearest_sensor:
        parts.append(
            f"Soil moisture: {nearest_sensor.get('soil_moisture', '?')}% | "
            f"Temp: {nearest_sensor.get('temperature', '?')}°C | "
            f"pH: {nearest_sensor.get('ph', '?')}"
        )
    else:
        parts.append("No nearest sensor data available.")
    parts.append("")
    parts.append("**Action**")
    h = plantation.get("ndvi_health", "unknown")
    actions = {
        "poor": "Immediate canopy inspection recommended. Check for heavy pest pressure, blast fungus, or root rot.",
        "fair": "Targeted foliar diagnostics. Review recent rainfall and diurnal temperature oscillation.",
        "good": "Routine monitoring. Fine-tune irrigation and nutrient banding.",
        "excellent": "Maintain current regime. Log as reference baseline for season comparison.",
    }
    parts.append(actions.get(h, "Continue standard monitoring."))
    return "\n".join(parts)


def persist_field_note(plantation_id: int, note: str) -> bool:
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute(
            "INSERT OR REPLACE INTO biologist_notes (plantation_id, note, generation_ts) VALUES (?, ?, ?)",
            (plantation_id, note, datetime.now(timezone.utc).isoformat()),
        )
        conn.commit()
        return True
    except Exception as e:
        print(f"biologist persistence error: {e}")
        return False
    finally:
        conn.close()


def biologist_answer(question: str, context: dict[str, Any]) -> str:
    q = question.lower()
    if "ndvi" in q:
        return ndvi_biology(context.get("ndvi"), context.get("ndvi_health", "unknown"))
    if "soil" in q or "root" in q:
        return soil_connectivity(context.get("area_ha"), context.get("crop_type"))
    if "stress" in q:
        h = context.get("ndvi_health", "unknown")
        return {
            "poor": "High stress — likely biotic agent or severe water deficit.",
            "fair": "Moderate stress — pay attention to diurnal variability.",
            "good": "Low stress — normal metabolic variation.",
            "excellent": "No stress detected — optimal homeostasis.",
        }.get(h, "Unknown.")
    return (
        "Available: NDVI biology, soil/rootzone analysis, stress assessment, and field notes. "
        "Ask 'why is NDVI low?' or 'what does the soil mean?' for biology-first answers."
    )
