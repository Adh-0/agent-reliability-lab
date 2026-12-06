
import time
import uuid

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from app.db.models import Payment, ProxyAttempt, ProxyRequest, TestRun

from app.db.dependencies import get_db
from app.db.models import (
    ProxyAttempt,
    ProxyRequest,
    TestRun,
)
from app.scenarios.config import get_scenario
from app.schemas import RunCreate, RunResponse, PaymentCreate

router = APIRouter()


@router.post("/runs", response_model=RunResponse)
def create_run(payload: RunCreate, db: Session = Depends(get_db)):
    try:
        scenario = get_scenario(payload.scenario_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    from app.scenarios.config import get_scenario_hash

    run = TestRun(
        run_id=uuid.uuid4(),
        scenario_name=payload.scenario_name,
        scenario_hash=get_scenario_hash(payload.scenario_name),
        protection_enabled=payload.protection_enabled,
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    return RunResponse(
        run_id=str(run.run_id),
        scenario_name=run.scenario_name,
        protection_enabled=run.protection_enabled,
    )


@router.post("/proxy/payments")
def proxy_payment(
    payload: PaymentCreate,
    run_id: uuid.UUID = Header(..., alias="X-Run-ID"),
    logical_id: str = Header(
        ..., alias="X-Logical-Request-ID", min_length=1, max_length=100
    ),
    client_id: str = Header(
        ..., alias="X-Client-ID", min_length=1, max_length=100
    ),
    idempotency_key: str | None = Header(
        default=None, alias="Idempotency-Key", min_length=1, max_length=255
    ),
    db: Session = Depends(get_db),
):
    # Resolve the run and its fixed, version-controlled scenario.
    run = db.get(TestRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")

    scenario = get_scenario(run.scenario_name)

    # Create one logical request per run, safely handling concurrent retries.
    request_id = uuid.uuid4()
    statement = (
        insert(ProxyRequest)
        .values(
            request_id=request_id,
            run_id=run_id,
            logical_request_id=logical_id,
        )
        .on_conflict_do_nothing(
            index_elements=["run_id", "logical_request_id"]
        )
        .returning(ProxyRequest.request_id)
    )
    inserted_request_id = db.execute(statement).scalar_one_or_none()

    if inserted_request_id is None:
        request_row = db.execute(
            select(ProxyRequest).where(
                ProxyRequest.run_id == run_id,
                ProxyRequest.logical_request_id == logical_id,
            )
        ).scalar_one()
        request_id = request_row.request_id
    else:
        request_id = inserted_request_id

    # Lock the logical request while allocating its next attempt number.
    db.execute(
        select(ProxyRequest)
        .where(ProxyRequest.request_id == request_id)
        .with_for_update()
    ).scalar_one()

    previous_attempt = db.execute(
        select(func.max(ProxyAttempt.attempt_no)).where(
            ProxyAttempt.request_id == request_id
        )
    ).scalar_one()

    attempt_no = (previous_attempt or 0) + 1
    attempt_id = uuid.uuid4()

    attempt = ProxyAttempt(
        attempt_id=attempt_id,
        request_id=request_id,
        attempt_no=attempt_no,
        state="started",
    )
    db.add(attempt)

    # Critical: persist the attempt and release the DB transaction
    # before any network call or injected delay.
    db.commit()

    fault = scenario["fault"]
    delay = scenario["delay_seconds"]

    if fault == "fail_before_forward":
        attempt.state = "failed_before_forward"
        attempt.completed_at = func.now()
        db.commit()

        time.sleep(delay)
        raise HTTPException(
            status_code=504,
            detail="Injected timeout before forwarding",
            headers={"X-Attempt-ID": str(attempt_id)},
        )

    # The proxy controls protection. It strips the key when protection is off.
    forwarded_headers = {
        "X-Client-ID": client_id,
        "X-Run-ID": str(run_id),
        "X-Logical-Request-ID": logical_id,
        "X-Attempt-ID": str(attempt_id),
    }
    if run.protection_enabled and idempotency_key:
        forwarded_headers["Idempotency-Key"] = idempotency_key

    try:
        with httpx.Client(timeout=10.0) as client:
            response = client.post(
                "http://127.0.0.1:8000/mock/payments",
                json=payload.model_dump(),
                headers=forwarded_headers,
            )
    except httpx.RequestError as exc:
        attempt.state = "forward_error"
        attempt.completed_at = func.now()
        db.commit()
        raise HTTPException(
            status_code=502,
            detail=f"Mock service request failed: {type(exc).__name__}",
        ) from exc

    attempt.status_code = response.status_code
    attempt.state = "succeeded" if response.is_success else "failed"
    attempt.completed_at = func.now()
    db.commit()

    # Withhold only the first successful response. Retries pass through.
    if (
        fault == "withhold_after_success"
        and attempt_no == 1
        and response.is_success
    ):
        time.sleep(delay)

    return JSONResponse(
        status_code=response.status_code,
        content=response.json(),
        headers={"X-Attempt-ID": str(attempt_id)},
    )


@router.get("/runs/{run_id}/report")
def get_run_report(
    run_id: uuid.UUID,
    db: Session = Depends(get_db),
):
    run = db.get(TestRun, run_id)

    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")

    requests = db.scalars(
        select(ProxyRequest).where(
            ProxyRequest.run_id == run_id
        )
    ).all()

    request_ids = [request.request_id for request in requests]

    attempts = []
    if request_ids:
        attempts = db.scalars(
            select(ProxyAttempt)
            .where(ProxyAttempt.request_id.in_(request_ids))
            .order_by(ProxyAttempt.started_at)
        ).all()

    operations = db.scalars(
        select(Payment).where(Payment.run_id == run_id)
    ).all()

    # Count operations per logical request to identify duplicate side effects.
    operation_counts = {}
    for operation in operations:
        logical_id = operation.logical_id
        operation_counts[logical_id] = (
            operation_counts.get(logical_id, 0) + 1
        )

    duplicate_operations = sum(
        count - 1
        for count in operation_counts.values()
        if count > 1
    )

    total_operations = len(operations)
    total_attempts = len(attempts)

    return {
        "run_id": str(run.run_id),
        "scenario": run.scenario_name,
        "protection_enabled": run.protection_enabled,
        "summary": {
            "logical_requests": len(requests),
            "total_attempts": total_attempts,
            "successful_attempts": sum(
                attempt.state == "succeeded" for attempt in attempts
            ),
            "failed_attempts": sum(
                attempt.state != "succeeded" for attempt in attempts
            ),
            "total_operations": total_operations,
            "duplicate_operations": duplicate_operations,
            "duplicate_rate": (
                round(duplicate_operations / total_operations, 4)
                if total_operations else 0
            ),
        },
        "attempts": [
            {
                "attempt_id": str(attempt.attempt_id),
                "attempt_no": attempt.attempt_no,
                "state": attempt.state,
                "status_code": attempt.status_code,
            }
            for attempt in attempts
        ],
        "operations": [
            {
                "payment_id": str(operation.payment_id),
                "logical_id": operation.logical_id,
                "amount_paise": operation.amount_paise,
                "status": operation.status,
                "attempt_id": (
                    str(operation.attempt_id)
                    if operation.attempt_id else None
                ),
            }
            for operation in operations
        ],
    }
