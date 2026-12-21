import pytest

from xerxes.cognition.eblis.planner import plan


def test_reject_out_of_scope_command():
    with pytest.raises(ValueError):
        plan("arm the robot")
