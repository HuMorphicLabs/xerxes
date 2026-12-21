from fastapi.testclient import TestClient


def test_eblis(client: TestClient) -> None:
    url = "/api/v1/eblis/command"
    r = client.post(url, json={"text": "Check ECHO"})
    assert r.is_success, r.text
    assert client.post(url, json={"text": " "}).status_code == 422
    assert not client.get("/api/v1/status").json()["armed"]
    assert r.json()["plan"][0]["subsystem"] == "echo"
    assert client.post(url, json={"text": "Delete people"}).status_code == 422
