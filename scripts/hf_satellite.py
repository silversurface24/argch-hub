#!/usr/bin/env python3
"""Satellite vision model cache + inference for biologist pipeline."""
from __future__ import annotations

import os
import sys
import hashlib
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
HF_CACHE = PROJECT / ".hf_cache"
os.environ.setdefault("HF_HOME", str(HF_CACHE))

def ensure_cache(repo_id: str = "nvidia/segformer-b0-finetuned-ade-512-512") -> str:
    """Download and cache a vision model for satellite inference."""
    HF_CACHE.mkdir(parents=True, exist_ok=True)
    cache_key = hashlib.sha256(repo_id.encode()).hexdigest()[:12]
    marker = HF_CACHE / f"ready_{cache_key}"
    if marker.exists():
        print(f"[hf_satellite] cache hit: {repo_id}")
        return str(HF_CACHE)
    print(f"[hf_satellite] downloading: {repo_id}")
    try:
        from huggingface_hub import snapshot_download
        path = snapshot_download(repo_id, local_dir=str(HF_CACHE / repo_id.replace("/", "_")))
        marker.write_text("ok")
        print(f"[hf_satellite] cached to {path}")
        return path
    except Exception as exc:
        raise SystemExit(f"[hf_satellite] {type(exc).__name__}: {exc}")

def run_inference(image_path: str | None = None):
    """Run a tiny inference pass using cached weights."""
    cache_path = ensure_cache()
    try:
        import numpy as np
        from PIL import Image
        from transformers import AutoImageProcessor, AutoModelForSemanticSegmentation
    except Exception as exc:
        raise SystemExit(f"[hf_satellite] missing dep: {exc}")

    if image_path and Path(image_path).exists():
        image = Image.open(image_path)
    else:
        print("[hf_satellite] no image supplied; generating synthetic placeholder patch")
        image = Image.fromarray(
            (np.random.rand(256, 256, 3) * 255).astype("uint8")
        )

    processor = AutoImageProcessor.from_pretrained(cache_path)
    model = AutoModelForSemanticSegmentation.from_pretrained(cache_path)
    inputs = processor(images=image, return_tensors="pt")
    outputs = model(**inputs)
    logits = outputs.logits
    classes = logits.argmax(dim=1)
    unique, counts = classes.unique(return_counts=True)
    summary = {int(k): int(v) for k, v in zip(unique.tolist(), counts.tolist())}
    print(f"[hf_satellite] semantic classes: {summary}")
    return summary

if __name__ == "__main__":
    img = sys.argv[1] if len(sys.argv) > 1 else ""
    run_inference(img or None)
