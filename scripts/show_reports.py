
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx
from sqlalchemy import select

from app.db.database import SessionLocal
from app.db.models import TestRun


BASE_URL = "http://127.0.0.1:8000"

targets = {
    ("withhold_after_success", False): "Protection OFF",
    ("withhold_after_success", True): "Protection ON",
    ("fail_before_forward", False): "Fail before forwarding",
}

latest_runs = {}

with SessionLocal() as db:
    runs = db.scalars(
        select(TestRun).order_by(TestRun.created_at.desc())
    ).all()

    for run in runs:
        key = (run.scenario_name, run.protection_enabled)
        if key in targets and key not in latest_runs:
            latest_runs[key] = str(run.run_id)

with httpx.Client(timeout=10.0) as client:
    for key, label in targets.items():
        run_id = latest_runs.get(key)

        if not run_id:
            print(f"\n{label}: No matching run found")
            continue

        response = client.get(
            f"{BASE_URL}/runs/{run_id}/report"
        )
        response.raise_for_status()

        print(f"\n=== {label} ===")
        print(json.dumps(response.json(), indent=2))

