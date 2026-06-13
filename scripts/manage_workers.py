#!/usr/bin/env python3
"""Manage Cloudflare Workers - list and delete."""

import json
import os
import urllib.request
import urllib.error

ACCOUNT_ID = os.environ.get("CLOUDFLARE_ACCOUNT_ID") or ""
API_TOKEN = os.environ.get("CLOUDFLARE_API_TOKEN") or ""

if not ACCOUNT_ID:
    print("❌ Set CLOUDFLARE_ACCOUNT_ID environment variable")
    exit(1)
if not API_TOKEN:
    print("❌ Set CLOUDFLARE_API_TOKEN environment variable")
    exit(1)

def get_workers():
    url = f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT_ID}/workers/scripts"
    headers = {"Authorization": f"Bearer {API_TOKEN}"}
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read().decode())

def delete_worker(name):
    url = f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT_ID}/workers/scripts/{name}"
    headers = {"Authorization": f"Bearer {API_TOKEN}"}
    req = urllib.request.Request(url, headers=headers, method="DELETE")
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read().decode())

if __name__ == "__main__":
    if not API_TOKEN:
        print("Set CLOUDFLARE_API_TOKEN environment variable")
        exit(1)
    
    data = get_workers()
    workers = data.get("result", [])
    print(f"Total workers: {len(workers)}")
    
    # Show first 10 workers
    for w in workers[:10]:
        print(f"  - {w.get('id', 'unknown')}")
    
    # Keep only AGX9 workers, delete others
    deleted = 0
    for w in workers:
        name = w.get("id", "")
        if name and not name.startswith("agx9"):
            print(f"Deleting: {name}")
            try:
                delete_worker(name)
                deleted += 1
            except Exception as e:
                print(f"Error deleting {name}: {e}")
    
    print(f"Deleted {deleted} workers")