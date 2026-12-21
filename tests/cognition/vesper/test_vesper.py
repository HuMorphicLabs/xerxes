from fastapi.testclient import TestClient


def test_vesper(client: TestClient) -> None:
    url = "/api/v1/vesper/test"
    r = client.post(url, json={"text": "Hello"})
    assert r.is_success, r.text
    assert client.post(url, json={"text": " "}).status_code == 422
    assert not client.get("/api/v1/status").json()["armed"]
