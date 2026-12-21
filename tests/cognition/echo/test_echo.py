from fastapi.testclient import TestClient


def test_echo(client: TestClient) -> None:
    url = "/api/v1/echo/test"
    r = client.post(url, json={"text": "Fictional"})
    assert r.is_success, r.text
    assert client.post(url, json={"text": " "}).status_code == 422
    assert not client.get("/api/v1/status").json()["armed"]
