#!/usr/bin/env python3
"""Cloudflare Workers API using official schemas."""

import json
import urllib.request
import os

ACCOUNT_ID = os.environ.get("CLOUDFLARE_ACCOUNT_ID") or ""
API_TOKEN = os.environ.get("CLOUDFLARE_API_TOKEN") or ""

if not ACCOUNT_ID:
    print("❌ Set CLOUDFLARE_ACCOUNT_ID environment variable")
    exit(1)
if not API_TOKEN:
    print("❌ Set CLOUDFLARE_API_TOKEN environment variable")
    exit(1)

def cf_request(path: str, method: str = "GET", body: dict = None):
    url = f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT_ID}{path}"
    headers = {
        "Authorization": f"Bearer {API_TOKEN}",
        "Content-Type": "application/json"
    }
    
    data = json.dumps(body).encode() if body else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode())
    except Exception as e:
        return {"error": str(e)}

def list_workers():
    return cf_request("/workers/scripts")

def get_worker(name: str):
    return cf_request(f"/workers/scripts/{name}")

def deploy_worker(name: str, content: str):
    return cf_request(f"/workers/scripts/{name}", "PUT", {"script": content})

def delete_worker(name: str):
    return cf_request(f"/workers/scripts/{name}", "DELETE")

if __name__ == "__main__":
    result = list_workers()
    workers = result.get("result", [])
    print(f"Total Workers: {len(workers)}")
    
    agx9_workers = [w for w in workers if w.get("id", "").startswith("agx9")]
    print(f"AGX9 Workers: {len(agx9_workers)}")
    for w in agx9_workers[:10]:
        print(f"  - {w.get('id')}")