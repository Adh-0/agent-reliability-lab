
import sys
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx
from sqlalchemy import select

from app.db.database import SessionLocal
from app.db.models import Payment, ProxyRequest, ProxyAttempt


BASE_URL = "http://127.0.0.1:8000"
AMOUNT = 25000


def create_run(client: httpx.Client, scenario: str, protection: bool) -> str:
    response = client.post(
        f"{BASE_URL}/runs",
        json={
            "scenario_name": scenario,
            "protection_enabled": protection,
        },
    )
    response.raise_for_status()
    return response.json()["run_id"]


def send_payment(
    client: httpx.Client,
    run_id: str,
    logical_id: str,
    client_id: str,
    idempotency_key: str,
    timeout: float,
):
    return client.post(
        f"{BASE_URL}/proxy/payments",
        json={"amount_paise": AMOUNT},
        headers={
            "X-Run-ID": run_id,
            "X-Logical-Request-ID": logical_id,
            "X-Client-ID": client_id,
            "Idempotency-Key": idempotency_key,
        },
        timeout=timeout,
    )


def inspect_run(run_id: str) -> tuple[int, list]:
    with SessionLocal() as db:
        payments = db.scalars(
            select(Payment).where(Payment.run_id == run_id)
        ).all()

        request = db.scalars(
            select(ProxyRequest).where(
                ProxyRequest.run_id == run_id
            )
        ).first()

        attempts = []
        if request:
            attempts = db.scalars(
                select(ProxyAttempt)
                .where(ProxyAttempt.request_id == request.request_id)
                .order_by(ProxyAttempt.attempt_no)
            ).all()

        return len(payments), [
            (attempt.attempt_no, attempt.state, attempt.status_code)
            for attempt in attempts
        ]


def run_retry_experiment(client: httpx.Client, protection: bool):
    mode = "ON" if protection else "OFF"
    run_id = create_run(client, "withhold_after_success", protection)

    client_id = f"experiment-{uuid4()}"
    logical_id = f"logical-{uuid4()}"
    idempotency_key = f"key-{uuid4()}"

    print(f"\n=== PROTECTION {mode} ===")
    print("Run:", run_id)

    try:
        first = send_payment(
            client,
            run_id,
            logical_id,
            client_id,
            idempotency_key,
            timeout=1.0,
        )
        raise AssertionError(
            f"Expected first request to time out, got HTTP {first.status_code}"
        )
    except httpx.ReadTimeout:
        print("Attempt 1: timed out as expected")

    retry = send_payment(
        client,
        run_id,
        logical_id,
        client_id,
        idempotency_key,
        timeout=10.0,
    )
    retry.raise_for_status()
    print("Attempt 2: retry succeeded")
    print("Returned payment:", retry.json()["payment_id"])

    payment_count, attempts = inspect_run(run_id)
    expected = 1 if protection else 2

    print("Payment records:", payment_count)
    print("Attempts:", attempts)

    assert payment_count == expected, (
        f"Protection {mode}: expected {expected} payments, "
        f"found {payment_count}"
    )
    assert len(attempts) == 2, f"Expected 2 attempts, found {len(attempts)}"

    print(f"PASS: protection {mode} produced {payment_count} payment(s)")


def run_pre_forward_experiment(client: httpx.Client):
    run_id = create_run(client, "fail_before_forward", False)

    print("\n=== FAIL BEFORE FORWARD ===")
    print("Run:", run_id)

    try:
        response = send_payment(
            client,
            run_id,
            f"logical-{uuid4()}",
            f"pre-forward-{uuid4()}",
            f"key-{uuid4()}",
            timeout=1.0,
        )
        raise AssertionError(
            f"Expected timeout, got HTTP {response.status_code}"
        )
    except httpx.ReadTimeout:
        print("Client timed out as expected")

    payment_count, attempts = inspect_run(run_id)

    print("Payment records:", payment_count)
    print("Attempts:", attempts)

    assert payment_count == 0, "Payment was created before forwarding"
    assert len(attempts) == 1, f"Expected 1 attempt, found {len(attempts)}"
    assert attempts[0][1] == "failed_before_forward"

    print("PASS: no payment was created")


def main():
    with httpx.Client(timeout=10.0) as client:
        health = client.get(f"{BASE_URL}/health")
        health.raise_for_status()

        run_retry_experiment(client, protection=False)
        run_retry_experiment(client, protection=True)
        run_pre_forward_experiment(client)

    print("\n================================")
    print("ALL EXPERIMENTS PASSED")
    print("================================")


if __name__ == "__main__":
    main()
