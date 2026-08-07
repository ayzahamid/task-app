import pytest


@pytest.mark.django_db
def test_health_reports_both_dependencies(client):
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"ok": True, "database": "up", "redis": "up"}
