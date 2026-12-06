import hashlib
import json


SCENARIOS = {
    "normal": {
        "fault": None,
        "delay_seconds": 0,
    },
    "fail_before_forward": {
        "fault": "fail_before_forward",
        "delay_seconds": 3,
    },
    "withhold_after_success": {
        "fault": "withhold_after_success",
        "delay_seconds": 3,
    },
}


def get_scenario(name: str) -> dict:
    scenario = SCENARIOS.get(name)

    if scenario is None:
        raise ValueError(f"Unknown scenario: {name}")

    return scenario


def get_scenario_hash(name: str) -> str:
    serialized = json.dumps(
        {"name": name, **get_scenario(name)},
        sort_keys=True,
        separators=(",", ":"),
    )

    return hashlib.sha256(serialized.encode()).hexdigest()