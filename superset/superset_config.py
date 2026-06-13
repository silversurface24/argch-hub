import os

# ─── Security ──────────────────────────────────────────────────────────────────
# SUPERSET_SECRET_KEY must be set in the environment — no hardcoded fallback
SECRET_KEY = os.environ["SUPERSET_SECRET_KEY"]

# ─── Database ──────────────────────────────────────────────────────────────────
SQLALCHEMY_DATABASE_URI = os.environ.get(
    "SUPERSET_SQLALCHEMY_URI",
    "sqlite:////app/superset_home/superset.db",
)

# ─── Feature Flags ─────────────────────────────────────────────────────────────
FEATURE_FLAGS = {
    "ENABLE_TEMPLATE_PROCESSING": True,
    "DASHBOARD_NATIVE_FILTERS": True,
    "DASHBOARD_CROSS_FILTERS": True,
    "EMBEDDABLE_CHARTS": True,
}

# ─── Performance ───────────────────────────────────────────────────────────────
# Cache backend via Redis if available
REDIS_URL = os.environ.get("AGX9_REDIS_URL", "redis://redis:6379/0")

CACHE_CONFIG = {
    "CACHE_TYPE": "RedisCache",
    "CACHE_DEFAULT_TIMEOUT": 300,
    "CACHE_KEY_PREFIX": "superset_",
    "CACHE_REDIS_URL": REDIS_URL,
}

DATA_CACHE_CONFIG = {
    "CACHE_TYPE": "RedisCache",
    "CACHE_DEFAULT_TIMEOUT": 900,
    "CACHE_KEY_PREFIX": "superset_data_",
    "CACHE_REDIS_URL": REDIS_URL,
}

# ─── Security Headers ──────────────────────────────────────────────────────────
TALISMAN_ENABLED = False  # Nginx handles TLS/headers in production
WTF_CSRF_ENABLED = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"

# ─── Row limit ─────────────────────────────────────────────────────────────────
ROW_LIMIT = 5000
VIZ_ROW_LIMIT = 10000
