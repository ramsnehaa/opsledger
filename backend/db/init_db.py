import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

DB_PATH = Path("backend/db/opsledger.db")
SCHEMA_PATH = Path("backend/db/schema.sql")


def seed_data(cursor: sqlite3.Cursor) -> None:
    now = datetime.now()

    # 10 customer accounts across tiers and regions
    accounts = [
        (101, "Tier 1", "EU"),
        (102, "Tier 1", ""),
        (103, "Tier 2", ""),
        (104, "Tier 2", "EU"),
        (105, "Tier 3", ""),
        (106, "Tier 3", "Remote"),
        (107, "Tier 1", ""),
        (108, "Tier 2", ""),
        (109, "Tier 3", ""),
        (110, "Tier 1", "EU"),
    ]
    cursor.executemany(
        "INSERT INTO accounts (customer_id, tier, regional_exceptions) VALUES (?, ?, ?)",
        accounts,
    )

    # 26 realistic orders, shipments, and a few past refunds
    order_specs = [
        ("ORD-1001", 101, "delivered", 120.00, 0, 0, 3, "Arrived fine, wants to return."),
        ("ORD-1002", 102, "delivered", 85.50, 0, 0, 10, "Outside 7-day addendum window."),
        ("ORD-1003", 103, "delivered", 64.00, 1, 0, 2, "Sale item return request."),
        ("ORD-1004", 104, "delivered", 99.00, 1, 0, 5, "EU sale item within 14 days."),
        ("ORD-1005", 105, "delivered", 45.00, 0, 1, 4, "Item arrived cracked."),
        ("ORD-1006", 106, "in_transit", 210.00, 0, 0, 2, "Still with carrier."),
        ("ORD-1007", 107, "delivered", 150.00, 0, 0, 1, "Recent Tier 1 order."),
        ("ORD-1008", 108, "delivered", 32.00, 0, 0, 6, "Within 7-day window."),
        ("ORD-1009", 109, "delivered", 180.00, 0, 0, 16, "Too old for refund."),
        ("ORD-1010", 110, "delivered", 75.00, 0, 0, 12, "EU customer, within 14 days."),
        ("ORD-1011", 101, "delivered", 240.00, 0, 1, 9, "Defective item reported late."),
        ("ORD-1012", 102, "cancelled", 55.00, 0, 0, 1, "Cancelled before dispatch."),
        ("ORD-1013", 103, "delivered", 110.00, 0, 0, 3, "Changed mind."),
        ("ORD-1014", 104, "delivered", 89.99, 1, 1, 2, "Sale item but defective."),
        ("ORD-1015", 105, "delivered", 40.00, 0, 0, 8, "Past 7-day addendum."),
        ("ORD-1016", 106, "delivered", 310.00, 0, 0, 5, "Standard refund request."),
        ("ORD-1017", 107, "in_transit", 60.00, 0, 0, 1, "Wants early refund while shipping."),
        ("ORD-1018", 108, "delivered", 130.00, 0, 0, 4, "Wrong size ordered."),
        ("ORD-1019", 109, "delivered", 95.00, 1, 0, 3, "Final sale discount."),
        ("ORD-1020", 110, "delivered", 205.00, 0, 0, 2, "No issues noted."),
        ("ORD-1021", 101, "delivered", 70.00, 0, 0, 6, "Package opened, unused."),
        ("ORD-1022", 102, "delivered", 145.00, 0, 0, 11, "Past addendum deadline."),
        ("ORD-1023", 103, "delivered", 58.00, 0, 1, 3, "Zipper broken on arrival."),
        ("ORD-1024", 104, "delivered", 190.00, 0, 0, 5, "Requested partial or full refund."),
        ("ORD-1025", 105, "delivered", 27.50, 0, 0, 1, "Duplicate order."),
        ("ORD-1026", 106, "delivered", 160.00, 0, 0, 20, "Old order outside all windows."),
    ]

    for order_id, customer_id, status, amount, is_sale, is_defective, days_ago, notes in order_specs:
        shipment_id = f"SHP-{order_id.split('-')[1]}"
        created_at = (now - timedelta(days=days_ago)).isoformat(timespec="seconds")
        updated_at = created_at
        cancelled = 1 if status == "cancelled" else 0

        cursor.execute(
            """
            INSERT INTO shipments (shipment_id, status, cancelled)
            VALUES (?, ?, ?)
            """,
            (shipment_id, status, cancelled),
        )
        cursor.execute(
            """
            INSERT INTO orders
                (order_id, customer_id, shipment_id, status, amount, is_sale, is_defective, customer_notes, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (order_id, customer_id, shipment_id, status, amount, is_sale, is_defective, notes, created_at, updated_at),
        )

    # 3 past refunds so the refunds table starts with realistic history
    past_refunds = [
        ("ORD-1012", 55.00, "Cancelled before dispatch [Cancellation Policy, 1.1]", "seed-key-1012", 1, (now - timedelta(days=1)).isoformat(timespec="seconds")),
        ("ORD-1005", 45.00, "Damaged/defective item [Damaged & Lost Shipments, 5.2]", "seed-key-1005", 1, (now - timedelta(days=2)).isoformat(timespec="seconds")),
        ("ORD-1025", 27.50, "Duplicate order within 7-day window [Refund Policy Addendum, 2.1]", "seed-key-1025", 1, (now - timedelta(hours=6)).isoformat(timespec="seconds")),
    ]
    cursor.executemany(
        """
        INSERT INTO refunds (order_id, refund_amount, reason, idempotency_key, approved, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        past_refunds,
    )


def init_db() -> None:
    if DB_PATH.exists():
        DB_PATH.unlink()
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        cursor.executescript(f.read())
    seed_data(cursor)
    conn.commit()
    conn.close()


if __name__ == "__main__":
    init_db()
    print(f"Initialized {DB_PATH}")
