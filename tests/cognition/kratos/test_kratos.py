from fastapi.testclient import TestClient


def test_kratos(client: TestClient) -> None:
    url = "/api/v1/kratos/preview"
    r = client.post(url, json={"text": "Standing"})
    assert r.is_success, r.text
    assert client.post(url, json={"text": " "}).status_code == 422
    assert not client.get("/api/v1/status").json()["armed"]
