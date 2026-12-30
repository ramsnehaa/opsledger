# OpsLedger

Minimal multi-turn support and refund assistant implementing **Part A (Knowledge base & citations)** and **Part B (Tools & rules in code)** of the Antbox AI Engineer Take-Home Assignment.

> Scope note: This repository intentionally implements Parts A & B (35 marks) plus a basic working UI with no external API key required. Chaos Mode / injection suite (Part C), automated evals (Part D), and Stretch items are not implemented here.

## What Is Included
- **Part A — Knowledge base & citations (15 marks)**
  - 10 Markdown policy documents in `backend/policies/`, including conflicting rules and the dated `Refund Policy Addendum.md` (2024-02-15).
  - Keyword overlap search in `backend/kb.py`.
  - Inline `[Document, Section]` citations on every policy answer.
  - Honest "I don't know" + escalation when no policy matches.
- **Part B — Tools & rules in code (20 marks)**
  - SQLite database (`backend/db/opsledger.db`) seeded with **10 accounts**, **26 orders/shipments**, and **3 past refunds** via `backend/db/init_db.py`.
  - 3 strictly typed tools in `backend/tools.py` with Pydantic schemas in `backend/models.py`:
    - `lookup_order`
    - `check_eligibility` (date windows, EU/sale/defective rules, and refund maths run purely in Python)
    - `execute_refund` (enforces unique `idempotency_key` so duplicate clicks/retries never refund twice)
  - Multi-turn `/chat` endpoint in `backend/main.py` (lets you supply a missing order ID or switch orders mid-conversation).
  - Human approval pop-up and read-only Orders/Refunds tables in `backend/static/index.html`.

## Run Locally
```bash
pip install -r requirements.txt
python backend/db/init_db.py
uvicorn backend.main:app --reload
```
Then open `http://127.0.0.1:8000` in your browser.

## API Endpoints
- `GET /` — Single-page chat UI + read-only Orders/Refunds tables
- `GET /health` — Health check
- `GET /orders` — List all orders
- `GET /refunds` — List all refunds
- `POST /lookup_order` — Look up an order and account tier
- `POST /check_eligibility` — Run refund eligibility rules in Python
- `POST /execute_refund` — Execute an approved refund with idempotency key
- `POST /chat` — Multi-turn chat endpoint

## Post-Mortem (Write Yourself)
_Add your own notes here if you build and run evals later._
