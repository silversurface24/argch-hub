#!/usr/bin/env python3
"""LINE Official Account integration for AGX9 notifications."""

import json
import os
import urllib.request
from typing import Any

LINE_TOKEN = os.environ.get("AGX9_LINE_TOKEN")
LINE_GROUP_ID = os.environ.get("AGX9_LINE_GROUP_ID")

def line_notify(message: str, image_url: str = None) -> bool:
    """Send notification to LINE OA."""
    if not LINE_TOKEN:
        print("LINE_TOKEN not set, skipping notification")
        return False
    
    url = "https://api.line.me/v2/bot/message/push"
    headers = {
        "Authorization": f"Bearer {LINE_TOKEN}",
        "Content-Type": "application/json"
    }
    
    payload: dict[str, Any] = {
        "to": LINE_GROUP_ID,
        "messages": [{"type": "text", "text": message}]
    }
    
    if image_url:
        payload["messages"] = [{"type": "image", "originalContentUrl": image_url, "previewImageUrl": image_url}]
    
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers=headers,
        method="POST"
    )
    
    try:
        with urllib.request.urlopen(req) as resp:
            return resp.status == 200
    except Exception as e:
        print(f"LINE notify error: {e}")
        return False

def alert_sync_complete(counts: dict[str, int]) -> None:
    """Send sync completion alert."""
    msg = f"AGX9 Sync Complete\nPlantations: {counts.get('plantations', 0)}\nSensors: {counts.get('sensors', 0)}\nTrucks: {counts.get('trucks', 0)}"
    line_notify(msg)

def alert_ndvi_critical(plantation: dict) -> None:
    """Send NDVI critical alert."""
    msg = f"NDVI ALERT: {plantation.get('name')} = {plantation.get('ndvi')} (status: {plantation.get('ndvi_health')})"
    line_notify(msg)

if __name__ == "__main__":
    line_notify("AGX9 System Test - Integration OK")