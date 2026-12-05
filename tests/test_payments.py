
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.db.database import SessionLocal
from app.db.models import Payment
from app.main import app


@pytest.fixture
def client():
    created_ids = []

    with TestClient(app) as test_client:
        yield test_client, created_ids

    # Clean up only records created by these tests.
    with SessionLocal() as db:
        if created_ids:
            db.execute(
                delete(Payment).where(Payment.payment_id.in_(created_ids))
            )
            db.commit()


@pytest.fixture
def payment_headers():
    return {"X-Client-ID": f"pytest-{uuid4()}"}


def test_create_payment(client, payment_headers):
    test_client, created_ids = client

    response = test_client.post(
        "/mock/payments",
        json={"amount_paise": 15000},
        headers=payment_headers,
    )

    assert response.status_code == 200

    data = response.json()
    assert data["amount_paise"] == 15000
    assert data["status"] == "succeeded"

    created_ids.append(UUID(data["payment_id"]))


def test_retrieve_payment(client, payment_headers):
    test_client, created_ids = client

    response = test_client.post(
        "/mock/payments",
        json={"amount_paise": 25000},
        headers=payment_headers,
    )

    assert response.status_code == 200

    payment_id = response.json()["payment_id"]
    created_ids.append(UUID(payment_id))

    retrieved = test_client.get(f"/mock/payments/{payment_id}")

    assert retrieved.status_code == 200
    assert retrieved.json()["amount_paise"] == 25000


def test_reject_invalid_amount(client, payment_headers):
    test_client, _ = client

    for amount in [0, -100, 150.50, True, "15000"]:
        response = test_client.post(
            "/mock/payments",
            json={"amount_paise": amount},
            headers=payment_headers,
        )

        assert response.status_code == 422


def test_unknown_payment_returns_404(client):
    test_client, _ = client

    response = test_client.get(f"/mock/payments/{uuid4()}")

    assert response.status_code == 404
