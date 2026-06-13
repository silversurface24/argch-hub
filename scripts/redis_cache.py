#!/usr/bin/env python3
"""Redis cache with geospatial indexing for AGX9 dashboard."""

import os
import json
from typing import Any

try:
    import redis
except ImportError:
    redis = None

REDIS_URL = os.environ.get("AGX9_REDIS_URL", "redis://localhost:6379/0")
PLANTATION_TTL = int(os.environ.get("AGX9_PLANTATION_TTL", "86400"))
_client = None

def get_client():
    global _client
    if _client is None and redis:
        _client = redis.from_url(REDIS_URL, decode_responses=True)
    return _client

def cache_plantation_geo(plantation_id: int, lat: float, lon: float, ndvi: float = None) -> bool:
    """Cache plantation with geospatial indexing."""
    client = get_client()
    if not client:
        return False
    
    key = f"plantation:{plantation_id}"
    client.geoadd("plantations:geo", lon, lat, key)
    
    data = {"id": plantation_id, "lat": lat, "lon": lon}
    if ndvi is not None:
        data["ndvi"] = ndvi
    
    client.set(key, json.dumps(data))
    return True

def query_nearby_plantations(lat: float, lon: float, radius_km: int = 10) -> list[dict]:
    """Query plantations within radius using geospatial index."""
    client = get_client()
    if not client:
        return []
    
    nearby = client.georadius("plantations:geo", lon, lat, radius_km, "km", withdist=True, withcoord=True)
    results = []
    for item in nearby:
        key, distance, coords = item
        data = client.get(key)
        if data:
            results.append({**json.loads(data), "distance_km": distance})
    return results

def cache_ndvi_tile(tile_id: str, data: dict, ttl: int = 300) -> bool:
    """Cache NDVI tile data."""
    client = get_client()
    if not client:
        return False
    return client.setex(f"ndvi_tile:{tile_id}", ttl, json.dumps(data))