import pytest

from fieldpilot.config import Settings


def test_demo_default():
    assert Settings().mode == "demo"
    with pytest.raises(ValueError):
        Settings(mode="servicenow")
