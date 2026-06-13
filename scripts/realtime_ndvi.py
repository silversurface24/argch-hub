#!/usr/bin/env python3
"""Real-time NDVI visualization for AGX9 GX11 dashboard."""

from __future__ import annotations

import json
import os
import time
import urllib.request
from datetime import datetime

import matplotlib.pyplot as plt
import matplotlib.animation as animation
import numpy as np

API_BASE = os.environ.get(
    "AGX9_API_BASE",
    "https://ndvi-map-worker.silversurfacebkk.workers.dev",
).rstrip("/")

TIMEOUT = int(os.environ.get("AGX9_API_TIMEOUT", "30"))
RETRY_ATTEMPTS = int(os.environ.get("AGX9_RETRY_ATTEMPTS", "3"))

def fetch_json(path: str):
    url = f"{API_BASE}{path}"
    last_exc = None
    for attempt in range(1, RETRY_ATTEMPTS + 1):
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                return json.loads(resp.read().decode())
        except Exception as exc:
            last_exc = exc
            if attempt < RETRY_ATTEMPTS:
                time.sleep(min(2 ** attempt, 10))
    raise RuntimeError(f"fetch_json failed after {RETRY_ATTEMPTS} attempts: {last_exc}")

def calculate_ndvi(nir, red):
    nir = np.array(nir, dtype=float)
    red = np.array(red, dtype=float)
    denom = nir + red
    denom[denom == 0] = 0.01
    return np.clip((nir - red) / denom, -1, 1)

NDVI_COLORS = {
    "poor": "#8B0000",
    "fair": "#FFA500", 
    "good": "#FFFF00",
    "excellent": "#008000",
}

fig, ax = plt.subplots(figsize=(12, 8))
ax.set_title("AGX9 GX11 Real-Time NDVI Visualization", fontsize=14, fontweight="bold")
scat = None
info_text = None

def init():
    ax.clear()
    ax.set_title("AGX9 GX11 Real-Time NDVI Visualization", fontsize=14, fontweight="bold")
    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")
    return scat, info_text

def animate(frame):
    global scat, info_text
    try:
        plantations = fetch_json("/api/plantations")
        for p in plantations:
            try:
                ndvi_data = fetch_json(f"/api/ndvi/plantation?lat={p['lat']}&lon={p['lon']}")
                p['ndvi'] = ndvi_data.get("ndvi")
            except:
                pass
        
        lats = [p.get("lat", 0) for p in plantations]
        lons = [p.get("lon", 0) for p in plantations]
        ndvis = [p.get("ndvi", 0) for p in plantations]
        names = [p.get("name", "Unknown")[:15] for p in plantations]
        
        ax.clear()
        ax.set_title(f"AGX9 GX11 Real-Time NDVI - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", fontsize=14)
        ax.set_xlabel("Longitude")
        ax.set_ylabel("Latitude")
        
        colors = []
        for ndvi in ndvis:
            if ndvi is None:
                colors.append("gray")
            elif ndvi >= 0.6:
                colors.append(NDVI_COLORS["excellent"])
            elif ndvi >= 0.4:
                colors.append(NDVI_COLORS["good"])
            elif ndvi >= 0.2:
                colors.append(NDVI_COLORS["fair"])
            else:
                colors.append(NDVI_COLORS["poor"])
        
        scatter = ax.scatter(lons, lats, c=colors, s=150, alpha=0.7, edgecolors="black")
        
        for i, (lon, lat, name, ndvi) in enumerate(zip(lons, lats, names, ndvis)):
            label = f"{name}: {ndvi:.2f}" if ndvi is not None else f"{name}: --"
            ax.annotate(label, (lon, lat), fontsize=8, xytext=(5, 5), textcoords="offset points")
        
        ax.grid(True, alpha=0.3)
        
    except Exception as e:
        ax.text(0.5, 0.5, f"Error: {e}", transform=ax.transAxes, ha="center", va="center")

if __name__ == "__main__":
    ani = animation.FuncAnimation(fig, animate, init_func=init, interval=10000, cache_frame_data=False)
    plt.tight_layout()
    plt.savefig("/tmp/ndvi_realtime.png", dpi=100)
    print("Real-time NDVI visualization running. Press Ctrl+C to stop.")
    try:
        ani.save("/tmp/ndvi_realtime.gif", writer="pillow", fps=1)
        print("Saved animation to /tmp/ndvi_realtime.gif")
    except:
        plt.show()
    plt.close()