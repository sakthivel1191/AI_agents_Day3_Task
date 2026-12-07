import pytest
import database
from fastapi.testclient import TestClient
from main import app
from tools_registry import TOOLS
from audit import mask_pii
from guardrails import execute_tool
@pytest.fixture
def client(tmp_path, monkeypatch):
    db_file = str(tmp_path / "test.db")
    monkeypatch.setattr(database, "DB_PATH", db_file)
    database.init_db()
    return TestClient(app)
def test_all_tools_have_risk():
    assert len(TOOLS) == 8
    assert TOOLS["query_sales"] == "READ"
    assert TOOLS["search_kb"] == "READ"
    assert TOOLS["fetch_api_data"] == "READ"
    assert TOOLS["draft_email"] == "WRITE"
    assert TOOLS["send_email"] == "SEND_DELETE"
    assert TOOLS["update_crm"] == "WRITE"
    assert TOOLS["delete_record"] == "SEND_DELETE"
    assert TOOLS["generate_report"] == "WRITE"
def test_send_email_without_approval():
    with pytest.raises(PermissionError):
        execute_tool(
            "send_email",
            {"to": "manager@x.com"}
        )
def test_delete_without_approval():
    with pytest.raises(PermissionError):
        execute_tool(
            "delete_record",
            {"record_id": 101}
        )
def test_read_tool_auto_approval():
    result = execute_tool(
        "query_sales",
        {}
    )
    assert result["sales"] == 482000
def test_write_tool_execution():
    result = execute_tool(
        "update_crm",
        {}
    )
    assert result["message"] == "CRM updated successfully"
def test_approve_email(client):
    response = client.post(
        "/run",
        json={
            "user_id": "user1",
            "task": "send_email"
        }
    )
    data = response.json()
    assert data["status"] == "PENDING"
    action_id = data["action_id"]
    approval = client.post(
        f"/pending-actions/{action_id}/approve"
    )
    assert approval.status_code == 200
    assert approval.json()["status"] == "COMPLETED"
    history = client.get(
        f"/runs/{data['run_id']}"
    ).json()
    assert history["run"]["status"] == "COMPLETED"
def test_reject_email(client):
    response = client.post(
        "/run",
        json={
            "user_id": "user2",
            "task": "send_email"
        }
    )
    data = response.json()
    action_id = data["action_id"]
    rejection = client.post(
        f"/pending-actions/{action_id}/reject"
    )
    assert rejection.status_code == 200
    assert rejection.json()["message"] == (
        "Agent: email not sent (rejected)"
    )
    history = client.get(
        f"/runs/{data['run_id']}"
    ).json()
    assert history["run"]["status"] == "COMPLETED"
    assert history["steps"][-1]["status"] == "REJECTED"
def test_email_masking():
    result = mask_pii("manager@x.com")
    assert result == "[EMAIL_MASKED]"
def test_hourly_limit(client):
    for i in range(5):
        response = client.post(
            "/run",
            json={
                "user_id": "limit_user",
                "task": "query_sales"
            }
        )
        assert response.status_code == 200
    response = client.post(
        "/run",
        json={
            "user_id": "limit_user",
            "task": "query_sales"
        }
    )
    assert response.status_code == 429
def test_runaway_loop(client):
    response = client.post(
        "/run",
        json={
            "user_id": "runaway_user",
            "task": "runaway"
        }
    )
    data = response.json()
    assert data["status"] == "budget_exceeded"
    history = client.get(
        f"/runs/{data['run_id']}"
    ).json()
    assert len(history["steps"]) == 15
    assert history["steps"][-1]["status"] == "budget_exceeded"
def test_usage_api(client):
    client.post(
        "/run",
        json={
            "user_id": "usage_user",
            "task": "query_sales"
        }
    )
    response = client.get("/usage")
    assert response.status_code == 200
    assert response.json()["total_tokens"] > 0
def test_pending_action_list(client):
    client.post(
        "/run",
        json={
            "user_id": "pending_user",
            "task": "send_email"
        }
    )
    response = client.get("/pending-actions")
    assert response.status_code == 200
    assert len(response.json()) == 1
def test_cancel_pending_run(client):
    response = client.post(
        "/run",
        json={
            "user_id": "cancel_user",
            "task": "send_email"
        }
    )
    run_id = response.json()["run_id"]
    cancel = client.post(
        f"/runs/{run_id}/cancel"
    )
    assert cancel.status_code == 200
    assert cancel.json()["status"] == "CANCELLED"
