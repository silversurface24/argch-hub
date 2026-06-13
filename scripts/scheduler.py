#!/usr/bin/env python3
"""
AGX9 GX11 Auto-Scheduler
Runs sync and deep-learning prediction loops with crash recovery,
jitter to avoid thundering herd, and structured logging.
"""

from __future__ import annotations

import logging
import os
import random
import subprocess
import sys
import time
from datetime import datetime, timezone

# ── Logging ───────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("/tmp/agx9_scheduler.log"),
    ],
)
logger = logging.getLogger("agx9.scheduler")

# ── Config from env ───────────────────────────────────────────────────────────
SCRIPTS_DIR   = os.path.dirname(os.path.abspath(__file__))
SYNC_SCRIPT   = os.path.join(SCRIPTS_DIR, "sync_api_to_sqlite.py")
DL_SCRIPT     = os.path.join(SCRIPTS_DIR, "ndvi_deep_learning.py")

SYNC_INTERVAL = int(os.environ.get("AGX9_SYNC_INTERVAL", 900))   # 15 min default
DL_INTERVAL   = int(os.environ.get("AGX9_DL_INTERVAL", 300))     # 5 min default
MAX_FAILURES  = int(os.environ.get("AGX9_MAX_FAILURES", 5))       # back-off after N fails
JITTER_RANGE  = float(os.environ.get("AGX9_JITTER_RANGE", 30))   # ±30s jitter


def run_script(path: str, label: str) -> bool:
    """Run a Python script as a subprocess. Returns True on success."""
    t0 = time.monotonic()
    logger.info("▶  Starting %s", label)
    try:
        result = subprocess.run(
            [sys.executable, path],
            capture_output=True,
            text=True,
            timeout=600,          # 10 min hard timeout per script
        )
        elapsed = time.monotonic() - t0
        if result.returncode == 0:
            logger.info("✅ %s completed in %.1fs", label, elapsed)
            if result.stdout.strip():
                for line in result.stdout.strip().splitlines()[-10:]:
                    logger.info("   %s", line)
            return True
        else:
            logger.error("❌ %s failed (exit %d) in %.1fs", label, result.returncode, elapsed)
            for line in result.stderr.strip().splitlines()[-20:]:
                logger.error("   %s", line)
            return False
    except subprocess.TimeoutExpired:
        logger.error("⏰ %s timed out after 600s — killing", label)
        return False
    except Exception as exc:
        logger.error("💥 %s raised exception: %s", label, exc, exc_info=True)
        return False


def jitter(base_interval: float) -> float:
    """Add random jitter to avoid thundering herd on restart."""
    return base_interval + random.uniform(-JITTER_RANGE, JITTER_RANGE)


def main() -> None:
    logger.info("═══════════════════════════════════════════════")
    logger.info("  AGX9 GX11 Auto-Scheduler started")
    logger.info("  Sync interval  : %ds (~%.1f min)", SYNC_INTERVAL, SYNC_INTERVAL / 60)
    logger.info("  DL interval    : %ds (~%.1f min)", DL_INTERVAL, DL_INTERVAL / 60)
    logger.info("  Jitter range   : ±%.0fs", JITTER_RANGE)
    logger.info("  Max failures   : %d before back-off", MAX_FAILURES)
    logger.info("═══════════════════════════════════════════════")

    last_sync  = 0.0
    last_dl    = 0.0
    sync_fails = 0
    dl_fails   = 0

    while True:
        now = time.time()

        # ── Sync task ─────────────────────────────────────────────────────────
        next_sync = last_sync + jitter(SYNC_INTERVAL)
        # Exponential back-off: double the wait after repeated failures
        if sync_fails > 0:
            backoff = min(SYNC_INTERVAL * (2 ** min(sync_fails, 4)), 3600)
            next_sync = last_sync + backoff
            logger.warning("⚠️  Sync back-off active: next attempt in ~%.0fs (fail #%d)", backoff, sync_fails)

        if now >= next_sync:
            ok = run_script(SYNC_SCRIPT, "sync_api_to_sqlite")
            last_sync = time.time()
            if ok:
                sync_fails = 0
            else:
                sync_fails += 1
                if sync_fails >= MAX_FAILURES:
                    logger.critical("🔴 Sync failed %d times consecutively — check API connectivity", sync_fails)

        # ── Deep-learning task ────────────────────────────────────────────────
        next_dl = last_dl + jitter(DL_INTERVAL)
        if dl_fails > 0:
            backoff = min(DL_INTERVAL * (2 ** min(dl_fails, 4)), 3600)
            next_dl = last_dl + backoff

        if now >= next_dl:
            ok = run_script(DL_SCRIPT, "ndvi_deep_learning")
            last_dl = time.time()
            dl_fails = 0 if ok else dl_fails + 1

        # ── Heartbeat every 5 min ─────────────────────────────────────────────
        if int(now) % 300 < 10:
            ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            logger.debug("💓 Heartbeat %s | sync_fails=%d dl_fails=%d", ts, sync_fails, dl_fails)

        time.sleep(10)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        logger.info("Scheduler stopped by user")
        sys.exit(0)