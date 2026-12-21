import pytest

from xerxes.cognition.odin.enrollment.images import validate


def test_invalid_upload():
    with pytest.raises(ValueError):
        validate(b"not a photograph")
