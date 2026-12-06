
import pytest

from app.scenarios.config import get_scenario, get_scenario_hash


def test_registered_scenarios():
    assert get_scenario("normal")["fault"] is None
    assert get_scenario("fail_before_forward")["fault"] == "fail_before_forward"
    assert get_scenario("withhold_after_success")["fault"] == "withhold_after_success"


def test_unknown_scenario_rejected():
    with pytest.raises(ValueError):
        get_scenario("unknown_scenario")


def test_scenario_hash_is_deterministic():
    assert get_scenario_hash("normal") == get_scenario_hash("normal")


def test_scenario_hash_changes_when_configuration_changes(monkeypatch):
    import app.scenarios.config as config

    original = config.SCENARIOS["normal"].copy()

    try:
        first_hash = config.get_scenario_hash("normal")
        monkeypatch.setitem(
            config.SCENARIOS,
            "normal",
            {"fault": None, "delay_seconds": 5},
        )
        second_hash = config.get_scenario_hash("normal")
        assert first_hash != second_hash
    finally:
        config.SCENARIOS["normal"] = original
