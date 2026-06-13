#!/usr/bin/env python3
"""Bootstrap AGX9 GX11 Superset dashboard from synced SQLite data."""

from __future__ import annotations

import json
import os
import sys
import time

DB_PATH = os.environ.get("AGX9_DB_PATH", "/app/data/agx9.db")
DASHBOARD_SLUG = "agx9-gx11-operations"
DASHBOARD_TITLE = "AGX9 GX11"


APPLE_METADATA = {
    "color_scheme": "supersetColors",
    "refresh_frequency": 900,
    "native_filter_configuration": [],
    "label_colors": {},
    "chart_configuration": {
        "apple_design": {
            "font_family": "-apple-system, BlinkMacSystemFont, SF Pro Display, Helvetica Neue",
            "primary_color": "#007AFF",
            "background": "#F2F2F7",
            "card_background": "#FFFFFF",
            "corner_radius": 16,
            "spacing": 20,
            "shadow": "0 4px 24px rgba(0,0,0,0.08)"
        }
    }
}


def wait_for_db(path: str, timeout: int = 120) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if os.path.exists(path) and os.path.getsize(path) > 0:
            return
        time.sleep(2)
    raise TimeoutError(f"SQLite database not found at {path}")


def get_or_create_database(session, Database):
    uri = f"sqlite:///{DB_PATH}"
    db = session.query(Database).filter_by(database_name="AGX9 GX11 Gateway").one_or_none()
    if db:
        db.sqlalchemy_uri = uri
        session.commit()
        return db

    db = Database(
        database_name="AGX9 GX11 Gateway",
        sqlalchemy_uri=uri,
        expose_in_sqllab=True,
        allow_run_async=False,
        allow_ctas=False,
        allow_cvas=False,
        allow_dml=False,
    )
    session.add(db)
    session.commit()
    return db


def get_or_create_dataset(session, SqlaTable, database_id: int, table_name: str):
    dataset = (
        session.query(SqlaTable)
        .filter_by(database_id=database_id, table_name=table_name)
        .one_or_none()
    )
    if dataset:
        return dataset

    dataset = SqlaTable(
        table_name=table_name,
        schema=None,
        database_id=database_id,
        owners=[],
    )
    session.add(dataset)
    session.commit()
    try:
        dataset.fetch_metadata()
        session.commit()
    except Exception:
        session.rollback()
    return dataset


def chart_params(viz_type: str, **extra) -> str:
    payload = {"viz_type": viz_type, **extra}
    return json.dumps(payload)


def get_or_create_chart(session, Slice, dataset, name: str, viz_type: str, params: dict):
    chart = session.query(Slice).filter_by(slice_name=name).one_or_none()
    if chart:
        chart.params = json.dumps(params)
        chart.viz_type = viz_type
        chart.datasource_id = dataset.id
        chart.datasource_type = "table"
        session.commit()
        return chart

    chart = Slice(
        slice_name=name,
        viz_type=viz_type,
        datasource_id=dataset.id,
        datasource_type="table",
        params=json.dumps(params),
        description=f"AGX9 GX11 — {name}",
    )
    session.add(chart)
    session.commit()
    return chart


def build_layout(chart_ids: dict[str, int]) -> dict:
    def row(row_id: str, children: list[str], width: int = 12, height: int = 50):
        return {
            row_id: {
                "type": "ROW",
                "id": row_id,
                "children": children,
                "meta": {"background": "BACKGROUND_TRANSPARENT"},
            },
            **{
                cid: {
                    "type": "CHART",
                    "id": cid,
                    "children": [],
                    "meta": {
                        "chartId": chart_ids[cid],
                        "width": width,
                        "height": height,
                    },
                }
                for cid in children
            },
        }

    layout = {
        "DASHBOARD_VERSION_KEY": "v2",
        "ROOT_ID": {"type": "ROOT", "id": "ROOT_ID", "children": ["TABS-TOP"]},
        "TABS-TOP": {
            "type": "TABS",
            "id": "TABS-TOP",
            "children": [
                "TAB-LOGISTICS",
                "TAB-PLANTATIONS",
                "TAB-SENSORS",
                "TAB-CARBON",
            ],
        },
        "TAB-LOGISTICS": {
            "type": "TAB",
            "id": "TAB-LOGISTICS",
            "meta": {"text": "Logistics", "defaultText": "Logistics"},
            "children": ["ROW-L1", "ROW-L2"],
        },
        "TAB-PLANTATIONS": {
            "type": "TAB",
            "id": "TAB-PLANTATIONS",
            "meta": {"text": "Plantations", "defaultText": "Plantations"},
            "children": ["ROW-P1", "ROW-P2"],
        },
        "TAB-SENSORS": {
            "type": "TAB",
            "id": "TAB-SENSORS",
            "meta": {"text": "Sensors", "defaultText": "Sensors"},
            "children": ["ROW-S1", "ROW-S2"],
        },
        "TAB-CARBON": {
            "type": "TAB",
            "id": "TAB-CARBON",
            "meta": {"text": "Carbon", "defaultText": "Carbon"},
            "children": ["ROW-C1", "ROW-C2"],
        },
    }

    layout.update(
        row("ROW-L1", ["CHART-logistics_fuel", "CHART-logistics_map"], width=6, height=50)
    )
    layout.update(
        row("ROW-L2", ["CHART-logistics_fleet", "CHART-logistics_stops"], width=6, height=50)
    )
    layout.update(
        row("ROW-P1", ["CHART-ndvi_bar", "CHART-ndvi_health"], width=6, height=50)
    )
    layout.update(
        row("ROW-P1-5", ["CHART-ndvi_predicted"], width=12, height=30)
    )
    layout.update(
        row("ROW-P2", ["CHART-plantation_map", "CHART-plantation_table"], width=6, height=50)
    )
    layout.update(
        row("ROW-S1", ["CHART-sensor_battery", "CHART-sensor_map"], width=6, height=50)
    )
    layout.update(
        row("ROW-S2", ["CHART-sensor_table"], width=12, height=45)
    )
    layout.update(
        row("ROW-C1", ["CHART-carbon_credits", "CHART-carbon_status"], width=6, height=50)
    )
    layout.update(
        row("ROW-C2", ["CHART-carbon_value", "CHART-carbon_table"], width=6, height=50)
    )
    return layout


def bootstrap() -> None:
    wait_for_db(DB_PATH)

    from superset.app import create_app

    app = create_app()
    with app.app_context():
        from superset import db
        from superset.connectors.sqla.models import SqlaTable
        from superset.models.core import Database
        from superset.models.dashboard import Dashboard
        from superset.models.slice import Slice

        session = db.session
        database = get_or_create_database(session, Database)

        ds_trucks = get_or_create_dataset(session, SqlaTable, database.id, "trucks")
        ds_stops = get_or_create_dataset(session, SqlaTable, database.id, "truck_stops")
        ds_plantations = get_or_create_dataset(session, SqlaTable, database.id, "plantations")
        ds_sensors = get_or_create_dataset(session, SqlaTable, database.id, "sensors")
        ds_carbon = get_or_create_dataset(session, SqlaTable, database.id, "carbon_credits")
        ds_ndvi_pred = get_or_create_dataset(session, SqlaTable, database.id, "ndvi_predictions")
        ds_biologist = get_or_create_dataset(session, SqlaTable, database.id, "biologist_notes")

        charts = {
            "logistics_fuel": get_or_create_chart(
                session,
                Slice,
                ds_trucks,
                "GX11 Fleet Fuel Levels",
                "dist_bar",
                {
                    "viz_type": "dist_bar",
                    "metrics": [{"expressionType": "SIMPLE", "column": {"column_name": "fuel"}, "aggregate": "AVG", "label": "Avg Fuel %"}],
                    "groupby": ["name"],
                    "order_desc": True,
                    "row_limit": 25,
                    "color_scheme": "AppleColors",
                },
            ),
            "logistics_map": get_or_create_chart(
                session,
                Slice,
                ds_trucks,
                "GX11 Active Routes Map",
                "deck_scatter",
                {
                    "viz_type": "deck_scatter",
                    "latitude": "lat",
                    "longitude": "lon",
                    "point_radius_fixed": {"type": "fixed", "value": 8000},
                    "color_picker": {"r": 0, "g": 122, "b": 255, "a": 0.8},
                    "groupby": ["name", "status", "route_name"],
                    "row_limit": 1000,
                },
            ),
            "logistics_fleet": get_or_create_chart(
                session,
                Slice,
                ds_trucks,
                "GX11 Fleet Status",
                "table",
                {
                    "viz_type": "table",
                    "all_columns": [
                        "name",
                        "driver",
                        "route_name",
                        "status",
                        "speed",
                        "fuel",
                        "last_updated",
                    ],
                    "row_limit": 50,
                },
            ),
            "logistics_stops": get_or_create_chart(
                session,
                Slice,
                ds_stops,
                "GX11 Route Stops",
                "table",
                {
                    "viz_type": "table",
                    "all_columns": ["truck_id", "stop_name", "stop_order", "status", "lat", "lon"],
                    "row_limit": 100,
                },
            ),
            "ndvi_bar": get_or_create_chart(
                session,
                Slice,
                ds_plantations,
                "GX11 Plantation NDVI",
                "dist_bar",
                {
                    "viz_type": "dist_bar",
                    "metrics": [{"expressionType": "SIMPLE", "column": {"column_name": "ndvi"}, "aggregate": "AVG", "label": "NDVI"}],
                    "groupby": ["name"],
                    "order_desc": True,
                    "color_scheme": "Greens",
                },
            ),
            "ndvi_health": get_or_create_chart(
                session,
                Slice,
                ds_plantations,
                "GX11 NDVI Health Mix",
                "pie",
                {
                    "viz_type": "pie",
                    "metric": {"expressionType": "SIMPLE", "column": {"column_name": "id"}, "aggregate": "COUNT", "label": "Count"},
                    "groupby": ["ndvi_health"],
                    "color_scheme": "AppleColors",
                },
            ),
            "ndvi_predicted": get_or_create_chart(
                session,
                Slice,
                ds_ndvi_pred,
                "GX11 Predicted NDVI (AI)",
                "dist_bar",
                {
                    "viz_type": "dist_bar",
                    "metrics": [{"expressionType": "SIMPLE", "column": {"column_name": "predicted_ndvi"}, "aggregate": "AVG", "label": "Predicted NDVI"}],
                    "groupby": ["plantation_id"],
                    "color_scheme": "Greens",
                },
            ),
            "plantation_map": get_or_create_chart(
                session,
                Slice,
                ds_plantations,
                "GX11 Plantation Map",
                "deck_scatter",
                {
                    "viz_type": "deck_scatter",
                    "latitude": "lat",
                    "longitude": "lon",
                    "point_radius_fixed": {"type": "fixed", "value": 12000},
                    "groupby": ["name", "crop_type", "ndvi_health"],
                    "row_limit": 1000,
                },
            ),
            "plantation_table": get_or_create_chart(
                session,
                Slice,
                ds_plantations,
                "GX11 Plantation Registry",
                "table",
                {
                    "viz_type": "table",
                    "all_columns": [
                        "name",
                        "crop_type",
                        "area_ha",
                        "ndvi",
                        "ndvi_health",
                        "ndvi_date",
                        "ndvi_tile",
                    ],
                    "row_limit": 50,
                },
            ),
            "sensor_battery": get_or_create_chart(
                session,
                Slice,
                ds_sensors,
                "GX11 Sensor Battery",
                "dist_bar",
                {
                    "viz_type": "dist_bar",
                    "metrics": [{"expressionType": "SIMPLE", "column": {"column_name": "battery"}, "aggregate": "AVG", "label": "Battery %"}],
                    "groupby": ["name"],
                    "color_scheme": "AppleColors",
                },
            ),
            "sensor_map": get_or_create_chart(
                session,
                Slice,
                ds_sensors,
                "GX11 Sensor Network Map",
                "deck_scatter",
                {
                    "viz_type": "deck_scatter",
                    "latitude": "lat",
                    "longitude": "lon",
                    "point_radius_fixed": {"type": "fixed", "value": 6000},
                    "groupby": ["name", "type", "battery"],
                    "row_limit": 1000,
                },
            ),
            "sensor_table": get_or_create_chart(
                session,
                Slice,
                ds_sensors,
                "GX11 IoT Sensor Readings",
                "table",
                {
                    "viz_type": "table",
                    "all_columns": [
                        "name",
                        "type",
                        "battery",
                        "soil_moisture",
                        "temperature",
                        "humidity",
                        "ph",
                        "nitrogen",
                        "phosphorus",
                        "potassium",
                    ],
                    "row_limit": 50,
                },
            ),
            "carbon_credits": get_or_create_chart(
                session,
                Slice,
                ds_carbon,
                "GX11 Carbon Credits by Project",
                "dist_bar",
                {
                    "viz_type": "dist_bar",
                    "metrics": [{"expressionType": "SIMPLE", "column": {"column_name": "credits"}, "aggregate": "SUM", "label": "Credits"}],
                    "groupby": ["project_name"],
                    "color_scheme": "AppleColors",
                },
            ),
            "carbon_status": get_or_create_chart(
                session,
                Slice,
                ds_carbon,
                "GX11 Carbon Status",
                "pie",
                {
                    "viz_type": "pie",
                    "metric": {"expressionType": "SIMPLE", "column": {"column_name": "id"}, "aggregate": "COUNT", "label": "Projects"},
                    "groupby": ["status"],
                    "color_scheme": "AppleColors",
                },
            ),
            "carbon_value": get_or_create_chart(
                session,
                Slice,
                ds_carbon,
                "GX11 Portfolio Value (USD)",
                "big_number_total",
                {
                    "viz_type": "big_number_total",
                    "metric": {
                        "expressionType": "SIMPLE",
                        "column": {"column_name": "total_value"},
                        "aggregate": "SUM",
                        "label": "Total Value",
                    },
                    "subheader": "Credits × price from Cloudflare gateway",
                },
            ),
            "carbon_table": get_or_create_chart(
                session,
                Slice,
                ds_carbon,
                "GX11 Carbon Registry",
                "table",
                {
                    "viz_type": "table",
                    "all_columns": [
                        "certificate_id",
                        "project_name",
                        "credits",
                        "price_per_credit",
                        "total_value",
                        "status",
                        "verified_at",
                    ],
                    "row_limit": 50,
                },
            ),
            "biologist_map_explainer": get_or_create_chart(
                session,
                Slice,
                ds_plantations,
                "Biologist Map Explanation",
                "markdown",
                {
                    "viz_type": "markdown",
                    "markdown_content": "# Biologist Companion\n\nSelect a plantation on the map to see:\n- Biological interpretation of NDVI\n- Soil and rootzone context\n- Microclimate sensor context\n- Recommended action\n\nPowered by live sync data.",
                },
            ),
            "biologist_field_notes": get_or_create_chart(
                session,
                Slice,
                ds_biologist,
                "Field Notes",
                "table",
                {
                    "viz_type": "table",
                    "all_columns": ["plantation_id", "note", "generation_ts"],
                    "row_limit": 50,
                },
            ),
        }

        chart_key_map = {
            "CHART-logistics_fuel": charts["logistics_fuel"].id,
            "CHART-logistics_map": charts["logistics_map"].id,
            "CHART-logistics_fleet": charts["logistics_fleet"].id,
            "CHART-logistics_stops": charts["logistics_stops"].id,
            "CHART-ndvi_bar": charts["ndvi_bar"].id,
            "CHART-ndvi_health": charts["ndvi_health"].id,
            "CHART-ndvi_predicted": charts["ndvi_predicted"].id,
            "CHART-plantation_map": charts["plantation_map"].id,
            "CHART-biologist_map_explainer": charts["biologist_map_explainer"].id,
            "CHART-biologist_field_notes": charts["biologist_field_notes"].id,
            "CHART-plantation_table": charts["plantation_table"].id,
            "CHART-sensor_battery": charts["sensor_battery"].id,
            "CHART-sensor_map": charts["sensor_map"].id,
            "CHART-sensor_table": charts["sensor_table"].id,
            "CHART-carbon_credits": charts["carbon_credits"].id,
            "CHART-carbon_status": charts["carbon_status"].id,
            "CHART-carbon_value": charts["carbon_value"].id,
            "CHART-carbon_table": charts["carbon_table"].id,
        }

        dashboard = session.query(Dashboard).filter_by(slug=DASHBOARD_SLUG).one_or_none()
        position = build_layout(chart_key_map)
        if not dashboard:
            dashboard = Dashboard(
                dashboard_title=DASHBOARD_TITLE,
                slug=DASHBOARD_SLUG,
                published=True,
                json_metadata=json.dumps(APPLE_METADATA),
            )
            session.add(dashboard)

        dashboard.position_json = json.dumps(position)
        dashboard.slices = list(charts.values())
        session.commit()
        print(f"Dashboard ready: /superset/dashboard/{DASHBOARD_SLUG}/")


def main() -> int:
    try:
        bootstrap()
        return 0
    except Exception as exc:
        print(f"Bootstrap failed: {exc}", file=sys.stderr)
        raise


if __name__ == "__main__":
    sys.exit(main())
