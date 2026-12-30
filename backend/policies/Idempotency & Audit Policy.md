## Idempotency & Audit Policy
### 8.1 Idempotency Keys
Every refund execution request must include a unique idempotency key to prevent duplicate payouts.

### 8.2 Audit Logging
All approved and rejected refund attempts must be logged with the order ID, amount, and policy rationale.
