#!/usr/bin/env python3
"""Check for and optionally delete duplicates in AGX9 database."""

import sqlite3
import sys
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "data" / "agx9.db"


def get_connection():
    """Get database connection."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def check_duplicates(conn):
    """Check for duplicates across all tables."""
    print("=" * 60)
    print("DUPLICATE CHECK REPORT")
    print("=" * 60)
    
    total_duplicates = 0
    
    # Check plantations
    print("\n[PLANTATIONS]")
    dup_query = """
        SELECT id, name, lat, lon, COUNT(*) as count 
        FROM plantations 
        GROUP BY name, lat, lon 
        HAVING count > 1
    """
    dups = conn.execute(dup_query).fetchall()
    if dups:
        print(f"  Found {len(dups)} duplicate group(s) by name/location")
        for dup in dups:
            print(f"    - ID {dup['id']}: {dup['name']} ({dup['lat']}, {dup['lon']}) - {dup['count']} copies")
            total_duplicates += dup['count'] - 1
    else:
        print("  ✓ No duplicates found by name/location")
    
    # Check sensors
    print("\n[SENSORS]")
    dup_query = """
        SELECT id, name, lat, lon, COUNT(*) as count 
        FROM sensors 
        GROUP BY name, lat, lon 
        HAVING count > 1
    """
    dups = conn.execute(dup_query).fetchall()
    if dups:
        print(f"  Found {len(dups)} duplicate group(s) by name/location")
        for dup in dups:
            print(f"    - ID {dup['id']}: {dup['name']} ({dup['lat']}, {dup['lon']}) - {dup['count']} copies")
            total_duplicates += dup['count'] - 1
    else:
        print("  ✓ No duplicates found by name/location")
    
    # Check trucks
    print("\n[TRUCKS]")
    dup_query = """
        SELECT id, name, driver, COUNT(*) as count 
        FROM trucks 
        GROUP BY name, driver 
        HAVING count > 1
    """
    dups = conn.execute(dup_query).fetchall()
    if dups:
        print(f"  Found {len(dups)} duplicate group(s) by name/driver")
        for dup in dups:
            print(f"    - ID {dup['id']}: {dup['name']} (driver: {dup['driver']}) - {dup['count']} copies")
            total_duplicates += dup['count'] - 1
    else:
        print("  ✓ No duplicates found by name/driver")
    
    # Check carbon credits
    print("\n[CARBON CREDITS]")
    dup_query = """
        SELECT id, certificate_id, project_name, COUNT(*) as count 
        FROM carbon_credits 
        GROUP BY certificate_id 
        HAVING count > 1
    """
    dups = conn.execute(dup_query).fetchall()
    if dups:
        print(f"  Found {len(dups)} duplicate group(s) by certificate_id")
        for dup in dups:
            print(f"    - ID {dup['id']}: {dup['certificate_id']} ({dup['project_name']}) - {dup['count']} copies")
            total_duplicates += dup['count'] - 1
    else:
        print("  ✓ No duplicates found by certificate_id")
    
    # Check truck stops
    print("\n[TRUCK STOPS]")
    dup_query = """
        SELECT id, truck_id, stop_name, stop_order, COUNT(*) as count 
        FROM truck_stops 
        GROUP BY truck_id, stop_name, stop_order 
        HAVING count > 1
    """
    dups = conn.execute(dup_query).fetchall()
    if dups:
        print(f"  Found {len(dups)} duplicate group(s) by truck_id/stop/order")
        for dup in dups:
            print(f"    - ID {dup['id']}: Truck {dup['truck_id']}, {dup['stop_name']} (order {dup['stop_order']}) - {dup['count']} copies")
            total_duplicates += dup['count'] - 1
    else:
        print("  ✓ No duplicates found by truck_id/stop/order")
    
    # Check biologist notes
    print("\n[BIOLOGIST NOTES]")
    dup_query = """
        SELECT plantation_id, note, COUNT(*) as count 
        FROM biologist_notes 
        GROUP BY plantation_id, note 
        HAVING count > 1
    """
    dups = conn.execute(dup_query).fetchall()
    if dups:
        print(f"  Found {len(dups)} duplicate note group(s)")
        for dup in dups:
            print(f"    - Plantation {dup['plantation_id']}: {dup['note'][:50]}... - {dup['count']} copies")
            total_duplicates += dup['count'] - 1
    else:
        print("  ✓ No duplicate notes found")
    
    # Check sensor readings (if exists)
    try:
        print("\n[SENSOR READINGS]")
        dup_query = """
            SELECT id, sensor_id, timestamp, COUNT(*) as count 
            FROM sensor_readings 
            GROUP BY sensor_id, timestamp 
            HAVING count > 1
        """
        dups = conn.execute(dup_query).fetchall()
        if dups:
            print(f"  Found {len(dups)} duplicate reading group(s)")
            for dup in dups:
                print(f"    - ID {dup['id']}: Sensor {dup['sensor_id']} at {dup['timestamp']} - {dup['count']} copies")
                total_duplicates += dup['count'] - 1
        else:
            print("  ✓ No duplicate sensor readings found")
    except sqlite3.OperationalError:
        print("  - Table sensor_readings not found (skipping)")
    
    print("\n" + "=" * 60)
    print(f"TOTAL DUPLICATE ROWS TO REMOVE: {total_duplicates}")
    print("=" * 60)
    
    return total_duplicates > 0


def delete_duplicates(conn):
    """Delete duplicates from all tables."""
    print("\n" + "=" * 60)
    print("DELETING DUPLICATES")
    print("=" * 60)
    
    total_deleted = 0
    
    # Delete duplicate plantations (keep the one with lowest ID)
    print("\n[PLANTATIONS]")
    delete_query = """
        DELETE FROM plantations 
        WHERE id NOT IN (
            SELECT MIN(id) FROM plantations 
            GROUP BY name, lat, lon
        )
    """
    cursor = conn.execute(delete_query)
    deleted = cursor.rowcount
    total_deleted += deleted
    print(f"  Deleted {deleted} duplicate plantation(s)")
    
    # Delete duplicate sensors
    print("\n[SENSORS]")
    delete_query = """
        DELETE FROM sensors 
        WHERE id NOT IN (
            SELECT MIN(id) FROM sensors 
            GROUP BY name, lat, lon
        )
    """
    cursor = conn.execute(delete_query)
    deleted = cursor.rowcount
    total_deleted += deleted
    print(f"  Deleted {deleted} duplicate sensor(s)")
    
    # Delete duplicate trucks
    print("\n[TRUCKS]")
    delete_query = """
        DELETE FROM trucks 
        WHERE id NOT IN (
            SELECT MIN(id) FROM trucks 
            GROUP BY name, driver
        )
    """
    cursor = conn.execute(delete_query)
    deleted = cursor.rowcount
    total_deleted += deleted
    print(f"  Deleted {deleted} duplicate truck(s)")
    
    # Delete duplicate carbon credits
    print("\n[CARBON CREDITS]")
    delete_query = """
        DELETE FROM carbon_credits 
        WHERE id NOT IN (
            SELECT MIN(id) FROM carbon_credits 
            GROUP BY certificate_id
        )
    """
    cursor = conn.execute(delete_query)
    deleted = cursor.rowcount
    total_deleted += deleted
    print(f"  Deleted {deleted} duplicate carbon credit(s)")
    
    # Delete duplicate truck stops
    print("\n[TRUCK STOPS]")
    delete_query = """
        DELETE FROM truck_stops 
        WHERE id NOT IN (
            SELECT MIN(id) FROM truck_stops 
            GROUP BY truck_id, stop_name, stop_order
        )
    """
    cursor = conn.execute(delete_query)
    deleted = cursor.rowcount
    total_deleted += deleted
    print(f"  Deleted {deleted} duplicate truck stop(s)")
    
    # Delete duplicate biologist notes
    print("\n[BIOLOGIST NOTES]")
    delete_query = """
        DELETE FROM biologist_notes 
        WHERE rowid NOT IN (
            SELECT MIN(rowid) FROM biologist_notes 
            GROUP BY plantation_id, note
        )
    """
    cursor = conn.execute(delete_query)
    deleted = cursor.rowcount
    total_deleted += deleted
    print(f"  Deleted {deleted} duplicate biologist note(s)")
    
    # Delete duplicate sensor readings (if exists)
    try:
        print("\n[SENSOR READINGS]")
        delete_query = """
            DELETE FROM sensor_readings 
            WHERE id NOT IN (
                SELECT MIN(id) FROM sensor_readings 
                GROUP BY sensor_id, timestamp
            )
        """
        cursor = conn.execute(delete_query)
        deleted = cursor.rowcount
        total_deleted += deleted
        print(f"  Deleted {deleted} duplicate sensor reading(s)")
    except sqlite3.OperationalError:
        print("  - Table sensor_readings not found (skipping)")
    
    conn.commit()
    
    print("\n" + "=" * 60)
    print(f"TOTAL ROWS DELETED: {total_deleted}")
    print("=" * 60)
    
    return total_deleted


def main():
    """Main entry point."""
    if not DB_PATH.exists():
        print(f"Error: Database not found at {DB_PATH}")
        sys.exit(1)
    
    conn = get_connection()
    
    try:
        has_duplicates = check_duplicates(conn)
        
        if has_duplicates and "--delete" in sys.argv:
            delete_duplicates(conn)
            print("\n✓ Duplicate cleanup completed successfully")
        elif has_duplicates:
            print("\n⚠ Duplicates found. Run with --delete to remove them.")
            print("   Example: python scripts/check_duplicates.py --delete")
        else:
            print("\n✓ No duplicates found in database")
        
    finally:
        conn.close()


if __name__ == "__main__":
    main()