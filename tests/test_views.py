import requests

from app import periods, project_data
from test_dashboard import url


def test_categories(url):
    assert len(requests.get(url + "/api/periods").json()["periods"]) == 16
    assert len(requests.get(url + "/api/projects").json()) == 3

    def get(project, category, key="2026-Q3", **params):
        response = requests.get(f"{url}/api/projects/{project}/{category}", params=dict(period=key, **params))
        assert response.ok, response.text
        result = response.json()
        assert result["context"]["id"] == key
        return result

    for category in project_data.CATEGORIES:
        result = get("P001", category)
        assert result["references"]
        for row in result["records"]:
            assert row["project"] == "P001"
            assert row.get("month", "2026-07") in periods.select("2026-Q3").months
    assert requests.get(url + "/api/projects/P001").json()["records"][0]["name"] == "Project Alpha"
    assert requests.get(url + "/api/projects/P999").status_code == 403
    beta = get("P002", "worklogs")
    print("Beta", beta["summary"])
    assert beta["summary"] == dict(unit="hours", planned=1920, actual=2112, variance=192)
    assert get("P002", "documents", field="customer_acceptance")["availability"] == "absent_from_inspected_sources"
    assert get("P001", "documents", field="financial_reconciliation")["availability"] == "not_yet_reviewed"
    assert get("P001", "documents", field="customer_acceptance")["availability"] == "available"
    gamma = get("P003", "tickets", "2026-11")
    assert gamma["summary"] == dict(open=2, blocked=1, completed=0, overdue=1)
    assert get("P003", "quality", "2026-01", field="failed")["availability"] == "unavailable"
    assert get("P001", "quality", "2026-01", field="failed")["records"] == [{"failed": 0}]
    assert get("P003", "milestones", "2026-11")["records"][0]["delay_days"] == 6
    assert get("P002", "financial", field="actual_cost")["records"][0]["value"] == "99800.00"
