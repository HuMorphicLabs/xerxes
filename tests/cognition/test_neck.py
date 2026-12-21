import pytest
from fastapi.testclient import TestClient

from xerxes.neck.models import Fit


def test_neck(client: TestClient) -> None:
    path = "/api/v1/neck/calibration"
    axes = ["neck_left", "neck_right", "neck_yaw"]

    def act(name: str, code: int = 200, **data: object) -> dict:
        result = client.post(path + "/" + name, json=data)
        assert result.status_code == code, result.text
        return result.json()

    act("jog", 422, axis=axes[0], delta=1, confirm=True)
    hardware = {
        k: {"channel": i + 18, "low": 1450, "neutral": 1460, "high": 1470, "model": "fixture"}
        for i, k in enumerate(axes)
    }
    act("start", 422, hardware=hardware)
    start = {"hardware": hardware, "assembly": "fixture", "unloaded": True, "confirm": True}
    act("start", **start)
    act("jog", 422, axis=axes[0], delta=7, confirm=True)
    act("jog", 422, axis=axes[0], delta=1)
    act("jog", axis=axes[0], delta=1, confirm=True)
    act("fit", 422, axis=axes[0])
    for axis in axes:
        for i in range(3):
            act("sample", axis=axis, command=1450 + 10 * i, measured_deg=i * 3, source="simulated")
        act("sample", 422, axis=axis, command=1450, measured_deg=1)
        act("fit", axis=axis)
    act("save", 422, confirm=True)
    act(
        "neutral",
        neutral={
            "horn_offsets_rad": [0] * 3,
            "pitch_roll_yaw_rad": [0] * 3,
            "aligned_without_preload": True,
            "branch": "fixture",
            "frame": "torso",
        },
    )
    act("validate")
    act("save", 422)
    record = act("save", confirm=True)
    assert record["state"] == "NEUTRAL_ESTABLISHED"
    act("abort")
    act("jog", 422, axis=axes[0], delta=1, confirm=True)
    assert act("restore", confirm=True, revision=1)["state"] == "INVALIDATED"
    assert not client.get(path).json()["physical_motion"]


def test_fit() -> None:
    fit = Fit(knots=[(1, 1.0), (2, 0.5), (4, -1.0)])
    assert fit.convert(fit.convert(3), True) == pytest.approx(3)
    with pytest.raises(ValueError):
        fit.convert(5)
    with pytest.raises(ValueError):
        Fit(knots=[(1, 0), (2, 1), (3, 0)])


def test_fixture(client: TestClient) -> None:
    url = "/api/v1/neck/kinematics/"
    q = [10, 5, 20]
    out = client.post(url + "inverse", json={"degrees": q}).json()
    assert out["synthetic"] and not out["physical"]
    assert client.post(url + "forward", json={"degrees": out["degrees"]}).json()[
        "degrees"
    ] == pytest.approx(q)
