#!/usr/bin/env python3
"""Deploy AGX9 NDVI Worker via Wrangler CLI."""

import os
import sys
import subprocess
import shutil
from pathlib import Path


def find_wrangler():
    """Locate wrangler binary with PATH fallback."""
    wrangler = shutil.which("wrangler")
    if wrangler:
        return wrangler
    candidates = [
        Path("/opt/homebrew/bin/wrangler"),
        Path.home() / ".npm-global" / "bin" / "wrangler",
        Path.home() / ".nvm" / "versions" / "node" / "v26.3.0" / "bin" / "wrangler",
    ]
    for candidate in candidates:
        if candidate.exists():
            return str(candidate)
    return None


def deploy():
    """Deploy worker using Wrangler."""
    worker_dir = Path(__file__).resolve().parent.parent / "worker"
    wrangler = find_wrangler()
    if not wrangler:
        print("ERROR: wrangler not found. Install with: npm install -g wrangler")
        return 1

    env = os.environ.copy()
    wrangler_dir = str(Path(wrangler).parent)
    path_sep = os.pathsep
    env["PATH"] = path_sep.join([wrangler_dir, env.get("PATH", "")])

    cmd = [
        wrangler,
        "deploy",
        "--cwd",
        str(worker_dir),
    ]

    result = subprocess.run(cmd, capture_output=True, text=True, env=env)
    print(result.stdout, end="")
    if result.stderr:
        print(result.stderr, end="")
    return result.returncode


if __name__ == "__main__":
    sys.exit(deploy())
