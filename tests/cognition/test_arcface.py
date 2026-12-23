from contextlib import nullcontext
from unittest.mock import Mock

import pytest

from xerxes.cognition.odin import tracking
from xerxes.cognition.odin.database.arc import match


def test_track_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = [0.0]
    model = Mock()
    model.detect.return_value = [([0, 0, 50, 50], object(), 0.96)]
    search = Mock(return_value=("one", 0.81, "matched"))
    allowed = {"one": "Example"}
    monkeypatch.setattr(tracking, "monotonic", lambda: clock[0])
    monkeypatch.setattr(tracking, "evaluate", search)
    monkeypatch.setattr(tracking, "authorized", lambda *_: allowed)
    t = tracking.Tracker(Mock(), model)
    for i in range(150):
        clock[0] = i / 30
        track = t.frame(b"")[0]
        assert track["person_id"] == "one"
        assert track["confidence"] == 0.96 and track["similarity"] == 0.81
    assert model.vector.call_count == search.call_count == 1
    clock[0] = 5
    t.frame(b"")
    assert search.call_count == 2
    allowed.clear()
    assert t.frame(b"")[0]["person_id"] is None
    model.detect.return_value = []
    assert t.frame(b"") == []
    model.detect.return_value = [([0, 0, 50, 50], None, 0.7)]
    assert t.frame(b"")[0]["track_id"] == 2
    assert search.call_count == 2
    model.detect.return_value = [([0, 0, 50, 50], object(), 0.96)]
    search.return_value = (None, 0.31, "weak")
    t.frame(b"")
    t.frame(b"")
    assert search.call_count == 3
    assert t.frame(b"")[0]["reason"] == "weak"
    clock[0] += 1
    t.frame(b"")
    assert search.call_count == 4
    model.detect.return_value *= 2
    assert all(r["track_id"] > 2 for r in t.frame(b""))
    assert search.call_count == 6


def test_ambiguous_match() -> None:
    db = Mock()
    db.transaction.return_value = nullcontext()
    probe = [1.0] + [0.0] * 511
    for scores, expected in [([], None), ([0.4], None), ([0.8, 0.77], None), ([0.8, 0.55], "0")]:
        db.query.return_value = [{"score": s, "person_id": str(i)} for i, s in enumerate(scores)]
        assert match(db, probe) == expected
    with pytest.raises(ValueError):
        match(db, [0.0] * 512)
