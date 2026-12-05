import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import asyncio
import uuid
import httpx

from app.db.database import SessionLocal
from app.db.models import Payment

BASE_URL = "http://127.0.0.1:8000"
CLIENT_ID = "concurrency-test"
IDEMPOTENCY_KEY = f"concurrent-{uuid.uuid4()}"
REQUEST_COUNT = 10


async def send_request(client: httpx.AsyncClient):
    response = await client.post(
        f"{BASE_URL}/mock/payments",
        headers={
            "X-Client-ID": CLIENT_ID,
            "Idempotency-Key": IDEMPOTENCY_KEY,
        },
        json={"amount_paise": 15000},
    )
    return response.status_code, response.json()


async def main():
    async with httpx.AsyncClient(
        timeout=30.0,
        limits=httpx.Limits(
            max_connections=REQUEST_COUNT,
            max_keepalive_connections=REQUEST_COUNT,
        ),
    ) as client:
        results = await asyncio.gather(
            *[send_request(client) for _ in range(REQUEST_COUNT)]
        )

    statuses = [status for status, _ in results]
    payment_ids = {
        body["payment_id"]
        for status, body in results
        if status == 200
    }

    db = SessionLocal()
    try:
        database_count = (
            db.query(Payment)
            .filter_by(
                client_id=CLIENT_ID,
                idempotency_key=IDEMPOTENCY_KEY,
            )
            .count()
        )
    finally:
        db.close()

    print("Requests sent:", REQUEST_COUNT)
    print("HTTP statuses:", statuses)
    print("Unique payment IDs:", len(payment_ids))
    print("Database payment count:", database_count)

    assert all(status == 200 for status in statuses), "Unexpected HTTP status"
    assert len(payment_ids) == 1, "Requests received different payment IDs"
    assert database_count == 1, "Duplicate payment records detected"

    print("\nPASS: 10 concurrent requests produced exactly one payment.")


if __name__ == "__main__":
    asyncio.run(main())