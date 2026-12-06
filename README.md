
# Agent Reliability Lab

A backend reliability-testing system demonstrating how retries after ambiguous network failures can create duplicate side effects—and how database-backed idempotency prevents them.

## The Problem

A client sends a payment request. The server successfully commits the payment, but the response is lost or delayed. The client cannot distinguish between:

- The request never being processed.
- The request succeeding but its response being lost.

The client retries. Without idempotency, the same logical operation can execute twice.

## Demonstration

The project uses a FastAPI proxy, a mock payment service, PostgreSQL, and deterministic fault injection.

| Experiment | Protection | Expected operations |
|---|---|---:|
| Response withheld, then retry | OFF | 2 |
| Response withheld, then retry | ON | 1 |
| Failure before forwarding | OFF | 0 |

The verifier reads persisted records and calculates duplicate operations and attempt statistics.

## Architecture

```text
                  Client
                    |
                    v
              FastAPI Proxy
                    |
          +---------+---------+
          |                   |
    Record attempt       Inject fault
          |                   |
          +---------+---------+
                    |
                    v
             Mock Payment API
                    |
                    v
                PostgreSQL
                    |
                    v
              Run Verifier
                    |
                    v
              JSON Report
```

## Tech Stack

- Python 3.13
- FastAPI
- PostgreSQL
- SQLAlchemy 2.x
- Alembic
- HTTPX
- Pydantic
- Pytest
- GitHub Actions

## Features

- Deterministic network-failure simulation.
- Separate proxy and mock database schemas.
- Logical request and individual attempt tracking.
- PostgreSQL-backed idempotency using atomic conflict handling.
- Same idempotency key and payload returns the original payment.
- Same key with a different payload returns HTTP 409.
- Configurable protection mode per test run.
- Database-backed experiment reports.
- Automated tests and CI.

## Local Setup

### 1. Clone the repository

```bash
git clone https://github.com/Adh-0/agent-reliability-lab.git
cd agent-reliability-lab
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure PostgreSQL

Create a PostgreSQL database named `agent_reliability_lab`.

Create `.env` in the project root:

```env
DATABASE_URL=postgresql+psycopg://postgres:YOUR_PASSWORD@localhost:5432/agent_reliability_lab
```

Replace `YOUR_PASSWORD` with your local PostgreSQL password.

### 5. Apply migrations

```bash
alembic upgrade head
```

### 6. Start the API

```bash
uvicorn app.main:app --reload
```

API documentation: http://127.0.0.1:8000/docs

## Run the Experiments

Keep the API server running. Open another terminal:

```bash
python scripts/run_experiments.py
```

The script automatically:

1. Creates experiment runs.
2. Sends a request with a short client timeout.
3. Simulates a retry after an ambiguous timeout.
4. Compares protection OFF and ON.
5. Verifies actual payment and attempt counts.
6. Exits with an assertion failure if results are incorrect.

## Generate Reports

```bash
python scripts/show_reports.py
```

Reports include:

- Logical request count.
- Total and successful attempts.
- Failed attempts.
- Total payment operations.
- Duplicate operations.
- Duplicate rate.
- Individual attempt and payment records.

## API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Health check |
| POST | `/runs` | Create an experiment run |
| POST | `/proxy/payments` | Submit a payment through the proxy |
| POST | `/mock/payments` | Mock payment service |
| GET | `/mock/payments/{payment_id}` | Retrieve a payment |
| GET | `/runs/{run_id}/report` | Retrieve experiment report |

## Reliability Design Decisions

- The proxy records an attempt before forwarding the request.
- Database transactions are committed before network calls.
- The proxy does not retry on behalf of the client.
- Idempotency is enforced atomically by PostgreSQL constraints.
- Payment amounts use integer paise rather than floating-point values.
- The proxy controls whether the idempotency key reaches the mock service.
- Test destinations are fixed; callers cannot supply arbitrary forwarding URLs.

## Project Structure

```text
app/
  db/
    database.py
    dependencies.py
    models.py
  proxy/
    router.py
  scenarios/
    config.py
  main.py
  schemas.py

scripts/
  run_experiments.py
  show_reports.py

tests/
  test_payments.py
  test_scenarios.py

alembic/
  versions/

.github/
  workflows/
    ci.yml
```

## Limitations

- The payment service is a local mock, not a real payment gateway.
- Fault injection currently uses deterministic delays.
- PostgreSQL is required.
- The proxy and mock service run within one FastAPI application for this version.
- Exactly-once execution cannot be guaranteed across arbitrary external systems that do not support idempotency or reconciliation.

## License

MIT
