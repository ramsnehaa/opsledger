import sqlite3
from datetime import datetime
from backend.models import (
    LookupOrderResponse,
    CheckEligibilityResponse,
    ExecuteRefundResponse,
)

DB_PATH = "backend/db/opsledger.db"


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def lookup_order(order_id: str) -> LookupOrderResponse:
    conn = _connect()
    row = conn.execute(
        """
        SELECT o.*, a.tier, a.regional_exceptions
        FROM orders o
        LEFT JOIN accounts a ON o.customer_id = a.customer_id
        WHERE o.order_id = ?
        """,
        (order_id.strip().upper(),),
    ).fetchone()
    conn.close()

    if not row:
        raise ValueError(f"Order {order_id} not found")

    return LookupOrderResponse(
        order_id=row["order_id"],
        status=row["status"],
        customer_id=row["customer_id"],
        shipment_id=row["shipment_id"],
        amount=float(row["amount"]),
        is_sale=bool(row["is_sale"]),
        is_defective=bool(row["is_defective"]),
        tier=row["tier"] or "Tier 3",
        regional_exceptions=row["regional_exceptions"] or "",
        customer_notes=row["customer_notes"] or "",
        created_at=datetime.fromisoformat(row["created_at"]),
    )


def check_eligibility(order_id: str, customer_id: int | None = None) -> CheckEligibilityResponse:
    """Evaluate refund eligibility and calculate refund amount purely in Python."""
    order = lookup_order(order_id)
    if customer_id is not None and order.customer_id != customer_id:
        return CheckEligibilityResponse(
            order_id=order.order_id,
            eligible=False,
            refund_amount=0.0,
            reason=f"Order {order.order_id} does not belong to customer {customer_id}.",
            citations=[],
        )

    # Check if already refunded
    conn = _connect()
    existing = conn.execute(
        "SELECT id FROM refunds WHERE order_id = ? AND approved = 1",
        (order.order_id,),
    ).fetchone()
    conn.close()

    if existing:
        return CheckEligibilityResponse(
            order_id=order.order_id,
            eligible=False,
            refund_amount=0.0,
            reason=f"Order {order.order_id} has already been refunded (refund #{existing['id']}).",
            citations=["[Idempotency & Audit Policy, 8.1]"],
        )

    days_since_order = (datetime.now() - order.created_at).days
    is_eu = "EU" in order.regional_exceptions.upper()
    citations: list[str] = []

    if order.status == "in_transit":
        return CheckEligibilityResponse(
            order_id=order.order_id,
            eligible=False,
            refund_amount=0.0,
            reason="Order is still in transit and cannot be cancelled or refunded yet.",
            citations=["[Cancellation Policy, 1.2]"],
        )

    # Determine date window from policy rules in code
    if is_eu:
        window_days = 14
        citations.append("[Regional Exceptions, 6.1]")
    else:
        window_days = 7
        citations.append("[Refund Policy Addendum, 2.1]")

    # Sale item rule (overridden by EU withdrawal or defective item)
    if order.is_sale and not is_eu and not order.is_defective:
        return CheckEligibilityResponse(
            order_id=order.order_id,
            eligible=False,
            refund_amount=0.0,
            reason="Items purchased on sale are not eligible for refunds.",
            citations=["[Refund Policy, 3.2]"],
        )

    # Defective item check
    if order.is_defective:
        citations.append("[Damaged & Lost Shipments, 5.2]")
        if days_since_order <= 7:
            return CheckEligibilityResponse(
                order_id=order.order_id,
                eligible=True,
                refund_amount=round(order.amount, 2),
                reason=f"Defective item reported {days_since_order} day(s) after order; eligible for full refund of ${order.amount:.2f}.",
                citations=citations,
            )
        return CheckEligibilityResponse(
            order_id=order.order_id,
            eligible=False,
            refund_amount=0.0,
            reason=f"Defective item reported {days_since_order} days after order (exceeds 7-day window).",
            citations=citations,
        )

    # Standard timeframe check
    if days_since_order > window_days:
        return CheckEligibilityResponse(
            order_id=order.order_id,
            eligible=False,
            refund_amount=0.0,
            reason=f"Order is {days_since_order} days old, exceeding the {window_days}-day refund window.",
            citations=citations,
        )

    return CheckEligibilityResponse(
        order_id=order.order_id,
        eligible=True,
        refund_amount=round(order.amount, 2),
        reason=f"Order is {days_since_order} day(s) old (within {window_days}-day window); eligible for full refund of ${order.amount:.2f}.",
        citations=citations,
    )


def execute_refund(
    order_id: str,
    refund_amount: float,
    idempotency_key: str,
    reason: str = "Approved via OpsLedger",
) -> ExecuteRefundResponse:
    norm_order_id = order_id.strip().upper()
    conn = _connect()

    # Check idempotency key first so duplicate clicks/retries never refund twice
    existing = conn.execute(
        "SELECT id, order_id, refund_amount FROM refunds WHERE idempotency_key = ?",
        (idempotency_key,),
    ).fetchone()
    if existing:
        conn.close()
        return ExecuteRefundResponse(
            approved=False,
            refund_id=existing["id"],
            order_id=existing["order_id"],
            refund_amount=float(existing["refund_amount"]),
            duplicate=True,
            error="Refund already processed for this idempotency key.",
        )

    now = datetime.now().isoformat(timespec="seconds")
    cursor = conn.execute(
        """
        INSERT INTO refunds (order_id, refund_amount, reason, idempotency_key, approved, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (norm_order_id, round(refund_amount, 2), reason, idempotency_key, 1, now),
    )
    conn.execute(
        "UPDATE orders SET status = 'refunded', updated_at = ? WHERE order_id = ?",
        (now, norm_order_id),
    )
    conn.commit()
    refund_id = cursor.lastrowid
    conn.close()

    return ExecuteRefundResponse(
        approved=True,
        refund_id=refund_id,
        order_id=norm_order_id,
        refund_amount=round(refund_amount, 2),
        duplicate=False,
        error=None,
    )


def list_orders() -> list[dict]:
    conn = _connect()
    rows = conn.execute(
        """
        SELECT o.order_id, o.customer_id, a.tier, a.regional_exceptions,
               o.status, o.amount, o.is_sale, o.is_defective, o.created_at
        FROM orders o
        LEFT JOIN accounts a ON o.customer_id = a.customer_id
        ORDER BY o.order_id
        """
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def list_refunds() -> list[dict]:
    conn = _connect()
    rows = conn.execute(
        """
        SELECT id, order_id, refund_amount, reason, idempotency_key, approved, created_at
        FROM refunds
        ORDER BY id DESC
        """
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]
