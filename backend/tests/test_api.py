"""FastAPI endpoint integration tests using Starlette/FastAPI TestClient."""

from __future__ import annotations

from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)


def test_health_endpoint() -> None:
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["database_exists"] is True


def test_dashboard_endpoints() -> None:
    ov = client.get("/api/dashboard/overview")
    assert ov.status_code == 200
    ov_data = ov.json()
    assert ov_data["products_tracked"] >= 1
    assert len(ov_data["demand_series"]) > 0
    assert len(ov_data["supplier_breakdown"]) >= 1

    alerts = client.get("/api/dashboard/alerts")
    assert alerts.status_code == 200
    assert "alerts" in alerts.json()

    health = client.get("/api/dashboard/inventory-health")
    assert health.status_code == 200
    assert len(health.json()["health_bars"]) == 4

    activity = client.get("/api/dashboard/recent-activity")
    assert activity.status_code == 200
    assert "items" in activity.json()


def test_inventory_endpoints() -> None:
    inv = client.get("/api/inventory")
    assert inv.status_code == 200
    items = inv.json()["items"]
    assert len(items) >= 1

    summary = client.get("/api/inventory/summary")
    assert summary.status_code == 200
    assert summary.json()["total_products"] == len(items)

    first_sku = items[0]["sku_id"]
    search = client.get(f"/api/inventory/search?q={first_sku}")
    assert search.status_code == 200
    assert any(it["sku_id"] == first_sku for it in search.json()["items"])

    detail = client.get(f"/api/inventory/{first_sku}")
    assert detail.status_code == 200
    assert detail.json()["item"]["sku_id"] == first_sku
    assert len(detail.json()["sales_trend"]) > 0

    missing = client.get("/api/inventory/NONEXISTENT_99999")
    assert missing.status_code == 404


def test_forecast_endpoints() -> None:
    prods = client.get("/api/forecast/products")
    assert prods.status_code == 200
    sku = prods.json()[0]["sku_id"]

    fc = client.get(f"/api/forecast/{sku}?model_name=MA7")
    assert fc.status_code == 200
    assert len(fc.json()["forecast"]) == 7

    gen = client.post("/api/forecast/generate", json={"sku_id": sku, "model_name": "Ridge", "history_window_days": 30})
    assert gen.status_code == 200
    assert gen.json()["metrics"]["model_name"] == "Ridge"

    ev = client.get(f"/api/forecast/{sku}/evaluation")
    assert ev.status_code == 200
    assert len(ev.json()["comparisons"]) >= 2


def test_supplier_endpoints() -> None:
    sups = client.get("/api/suppliers")
    assert sups.status_code == 200
    assert len(sups.json()) >= 1

    summary = client.get("/api/suppliers/summary")
    assert summary.status_code == 200
    assert summary.json()["total_messages"] >= 1

    msgs = client.get("/api/suppliers/messages")
    assert msgs.status_code == 200
    msg_list = msgs.json()["messages"]
    assert len(msg_list) >= 1
    for m in msg_list:
        assert not m["sku_id"].startswith(("SKU_HIGH", "SKU_MOD"))

    msg_id = msg_list[0]["message_id"]
    detail = client.get(f"/api/suppliers/messages/{msg_id}")
    assert detail.status_code == 200
    assert detail.json()["message_id"] == msg_id

    alerts = client.get("/api/suppliers/alerts")
    assert alerts.status_code == 200

    analyzed = client.post(
        "/api/suppliers/analyze",
        json={"message_text": "Shipment delayed by 3 days due to customs clearance."},
    )
    assert analyzed.status_code == 200
    assert analyzed.json()["risk_status"] == "CONFIRMED_DELAY"
    assert analyzed.json()["reported_delay_days"] == 3


def test_optimization_and_procurement_endpoints() -> None:
    settings_res = client.get("/api/optimization/settings")
    assert settings_res.status_code == 200

    recs = client.get("/api/procurement/recommendations")
    assert recs.status_code == 200
    rec_items = recs.json()["recommendations"]
    assert len(rec_items) >= 1
    sku = rec_items[0]["sku_id"]

    opt = client.get(f"/api/optimization/{sku}")
    assert opt.status_code == 200
    assert opt.json()["sku_id"] == sku

    rec_sku = client.get(f"/api/procurement/recommendations/{sku}")
    assert rec_sku.status_code == 200
    assert rec_sku.json()["sku_id"] == sku

    # Test recalculation with Policy B then restore Policy C
    recalc_b = client.post(
        "/api/optimization/recalculate",
        json={"policy_name": "Policy B", "top_n_skus": 5, "service_level": 0.95, "base_lead_time_days": 7},
    )
    assert recalc_b.status_code == 200
    assert recalc_b.json()["settings"]["policy_name"] == "Policy B"

    recalc_c = client.post(
        "/api/optimization/recalculate",
        json={"policy_name": "Policy C", "top_n_skus": 5, "service_level": 0.95, "base_lead_time_days": 7},
    )
    assert recalc_c.status_code == 200


def test_policy_comparison_endpoints() -> None:
    res = client.get("/api/policies/results")
    assert res.status_code == 200
    assert len(res.json()["policies"]) == 3

    comp = client.get("/api/policies/comparison")
    assert comp.status_code == 200
    assert len(comp.json()["sku_results"]) >= 3
