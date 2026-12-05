# Agent Reliability Lab

A backend reliability-testing lab that demonstrates how ambiguous failures,
timeouts, and retries can cause duplicate side effects.

## Current Status

- [x] FastAPI application initialized
- [x] Health endpoint implemented
- [ ] Mock payment service
- [ ] PostgreSQL persistence
- [ ] Idempotency protection
- [ ] Fault-injection proxy
- [ ] Reliability verifier

## Requirements

- Python 3.13+
- pip

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt


Run
python -m uvicorn app.main:app --reload


Endpoints
MethodEndpointPurpose
GET/healthApplication health check
GET/docsInteractive API documentation

