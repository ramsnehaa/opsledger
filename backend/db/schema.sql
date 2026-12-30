-- Create tables
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY,
    order_id TEXT UNIQUE NOT NULL,
    customer_id INTEGER NOT NULL,
    shipment_id TEXT NOT NULL,
    status TEXT NOT NULL,
    amount REAL NOT NULL,
    is_sale INTEGER DEFAULT 0,
    is_defective INTEGER DEFAULT 0,
    customer_notes TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS refunds (
    id INTEGER PRIMARY KEY,
    order_id TEXT NOT NULL,
    refund_amount REAL NOT NULL,
    reason TEXT,
    idempotency_key TEXT UNIQUE NOT NULL,
    approved INTEGER DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS accounts (
    id INTEGER PRIMARY KEY,
    customer_id INTEGER UNIQUE NOT NULL,
    tier TEXT NOT NULL,
    regional_exceptions TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS shipments (
    id INTEGER PRIMARY KEY,
    shipment_id TEXT UNIQUE NOT NULL,
    status TEXT NOT NULL,
    cancelled INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS policies (
    id INTEGER PRIMARY KEY,
    doc_name TEXT NOT NULL,
    section TEXT NOT NULL,
    content TEXT NOT NULL,
    date TEXT
);

-- Seed policies (idempotent via INSERT OR IGNORE / clean reset in init_db.py)
INSERT INTO policies (doc_name, section, content, date) VALUES
('Refund Policy', '2.1', 'Refunds must be processed within 14 days of order placement.', NULL),
('Refund Policy Addendum', '2.1', 'Refunds must be processed within 7 days of order placement (supersedes Refund Policy 2.1).', '2024-02-15'),
('Refund Policy', '3.2', 'Items purchased on sale are not eligible for refunds.', NULL),
('Shipping & SLA', '1.3', 'Delivery time is 5 days for Tier 1 customers.', NULL),
('Account Tier Rules', '2.2', 'Tier 3 customers get 7-day delivery.', NULL),
('Account Tier Rules', '2.3', 'Tier 1 accounts receive priority review within 24 hours for disputed refunds.', NULL),
('Regional Exceptions', '6.1', 'EU customers get a 14-day withdrawal window regardless of promotional pricing.', NULL),
('Damaged & Lost Shipments', '5.2', 'Defective or damaged items reported within 7 days of delivery qualify for a full refund.', NULL);
