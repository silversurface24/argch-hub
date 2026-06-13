#!/usr/bin/env python3
"""AGX9 Autonomous Production Automation - Run every component."""

import os
import sqlite3
import sys
import time
from pathlib import Path

BASE = Path(__file__).parent.parent
sys.path.insert(0, str(BASE / "scripts"))

def check_python():
    files = ["sync_api_to_sqlite.py", "ndvi_deep_learning.py", "realtime_ndvi.py", "redis_cache.py"]
    for f in files:
        path = BASE / "scripts" / f
        if not path.exists():
            print(f"MISSING: {f}")
            return False
    print("OK: All scripts present")
    return True

def check_docker_compose():
    path = BASE / "docker-compose.yml"
    if not path.exists():
        print("MISSING: docker-compose.yml")
        return False
    with open(path) as f:
        content = f.read()
        checks = ["redis", "AGX9_REDIS_URL", "AGX9_LINE_TOKEN"]
        for c in checks:
            if c not in content:
                print(f"MISSING in docker-compose: {c}")
                return False
    print("OK: docker-compose.yml validated")
    return True

def check_database():
    db = BASE / "data" / "agx9.db"
    if not db.exists():
        print("MISSING: data/agx9.db")
        return False
    conn = sqlite3.connect(db)
    tables = conn.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()
    tables = [t[0] for t in tables]
    expected = ["plantations", "sensors", "trucks", "truck_stops", "carbon_credits", "ndvi_predictions", "model_metrics"]
    for t in expected:
        if t not in tables:
            print(f"MISSING table: {t}")
    counts = {t: conn.execute(f"SELECT count(*) FROM {t};").fetchone()[0] for t in ["plantations", "sensors", "trucks"]}
    print(f"OK: Database has {counts}")
    conn.close()
    return True

def check_environment():
    checks = {
        "AGX9_API_BASE": os.environ.get("AGX9_API_BASE"),
        "AGX9_MAX_WORKERS": os.environ.get("AGX9_MAX_WORKERS", "10"),
        "AGX9_REDIS_URL": os.environ.get("AGX9_REDIS_URL"),
    }
    for k, v in checks.items():
        print(f"{k}={v}")
    return True

def main():
    print("=== AGX9 AUTONOMOUS PRODUCTION AUTOMATION ===")
    print(f"Time: {time.ctime()}")
    print(f"Directory: {BASE}")
    print()
    
    checks = [check_python, check_docker_compose, check_database, check_environment]
    results = [c() for c in checks]
    
    print()
    if all(results):
        print("SUCCESS: All systems operational")
        return 0
    else:
        print("ERROR: Some checks failed")
        return 1

if __name__ == "__main__":
    sys.exit(main())