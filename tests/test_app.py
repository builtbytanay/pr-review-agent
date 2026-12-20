from fastapi.testclient import TestClient

from backend import domain
from backend.main import app


def test_full_mcp_approval_and_memory(tmp_path, monkeypatch):
    monkeypatch.setenv("APP_DB", str(tmp_path / "test.db"))
    with TestClient(app) as client:
        config = client.get("/api/workspace").json()
        response = client.post("/api/runs", json={"payload": config["sample"]})
        assert response.status_code == 200, response.text
        run = response.json()
        assert len(run["evidence"]) == len(domain.TOOLS)
        assert run["status"] == "pending_review"
        assert [step["stage"] for step in run["trace"]][-2:] == ["draft", "review"]
        assert client.get("/api/workspace").json()["actions"] == []
        result = client.post(f"/api/runs/{run['id']}/approve", json={"report": "Human edited plan"})
        assert result.status_code == 200
        assert client.post(f"/api/runs/{run['id']}/approve", json={"report": "again"}).status_code == 409
        workspace = client.get("/api/workspace").json()
        assert workspace["runs"][0]["status"] == "approved"
        assert workspace["runs"][0]["report"] == "Human edited plan"
        assert len(workspace["actions"]) == 1


def test_rejection_and_validation(tmp_path, monkeypatch):
    monkeypatch.setenv("APP_DB", str(tmp_path / "test.db"))
    with TestClient(app) as client:
        sample = client.get("/api/workspace").json()["sample"]
        assert client.post("/api/runs", json={"payload": {}}).status_code == 422
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        assert client.post("/api/runs", json={"payload": sample, "live": True}).status_code == 422
        run = client.post("/api/runs", json={"payload": sample}).json()
        assert client.post(f"/api/runs/{run['id']}/reject", json={"report": "Rejected"}).status_code == 200
        assert client.get("/api/workspace").json()["actions"] == []
        assert client.post("/api/runs/missing/approve", json={"report": "x"}).status_code == 404
