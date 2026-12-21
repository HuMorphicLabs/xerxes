from fastapi.testclient import TestClient


def test_registry(client: TestClient) -> None:
    root = "/api/v1/"
    items = client.get(root + "cognition/services").json()
    assert len(items) == 5 and all(s["status"] == "RUNNING" for s in items), items
    for item in items:
        name = item["id"]
        assert client.get(root + name + "/status").json()["id"] == name
        for action in ("stop", "start", "restart", "test"):
            r = client.post(root + "cognition/services/" + name + "/" + action)
            assert r.is_success, r.text
    assert not client.get(root + "status").json()["armed"]
    assert client.get(root + "cognition/status").json()["events"][0]["correlation_id"]


def test_disabled(client: TestClient) -> None:
    url = "/api/v1/cognition/services/echo/"
    assert client.post(url + "disable").json()["status"] == "DISABLED"
    assert client.post(url + "test").status_code == 422
    assert client.get("/api/v1/odin/status").json()["status"] == "RUNNING"
    assert client.post(url + "enable").json()["status"] == "RUNNING"
