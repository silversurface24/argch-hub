# AGX9 Superset Dashboard - Development Guide

## Quick Start

```bash
# Run sync
python3 scripts/sync_api_to_sqlite.py

# Run with Docker
docker compose up --build

# Environment variables
export AGX9_API_BASE="https://ndvi-map-worker.silversurfacebkk.workers.dev"
export AGX9_API_TIMEOUT="60"
export AGX9_MAX_WORKERS="10"
export AGX9_RETRY_ATTEMPTS="3"
export AGX9_REDIS_URL="redis://localhost:6379/0"
export AGX9_LINE_TOKEN="your_line_bot_token"  # Optional

# Deploy worker
export CF_API_TOKEN="your_token"
export CF_ACCOUNT_ID="your_account_id"
python3 scripts/deploy_worker.py
```

## Commands

| Command | Description |
|---------|-------------|
| `scripts/sync_api_to_sqlite.py` | Sync API to SQLite |
| `scripts/scheduler.py` | Continuous sync |
| `scripts/bootstrap_dashboard.py` | Create Superset charts |
| `scripts/ndvi_deep_learning.py` | ML predictions |
| `scripts/deploy_worker.py` | Deploy to Cloudflare |

## Docker Services

| Service | Port | Purpose |
|---------|------|---------|
| superset | 8088 | Dashboard UI |
| redis | 6379 | Geospatial cache |
| web | 8080 | Landing page |

## Production Checklist

- [x] Parallel NDVI fetching (3.8x speedup)
- [x] UPSERT instead of DELETE+INSERT
- [x] Database indexes on foreign keys
- [x] Retry logic with exponential backoff
- [x] Redis for geospatial indexing
- [x] LINE notification support