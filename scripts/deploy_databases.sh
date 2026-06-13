#!/bin/bash
# Deploy AGX9 databases

DATABASES=(
  "agx9-ndvi-main"
  "agx9-sensors"
  "agx9-plantations"
  "agx9-trucks"
  "agx9-carbon"
  "agx9-weather"
  "agx9-soil"
  "agx9-harvest"
  "agx9-analytics"
  "agx9-users"
)

for db in "${DATABASES[@]}"; do
  echo "Creating $db..."
  wrangler d1 create "$db" || echo "Skip $db (exists or limit)"
done

echo "Database deployment complete"