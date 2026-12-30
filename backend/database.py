import os
import sqlite3
from pathlib import Path

DB_PATH = Path(
    os.environ.get(
        "ARIA_DATABASE_PATH",
        str(Path(__file__).resolve().parent / "aria.db")
    )
).expanduser()


def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


DEMO_ORDERS = [
    (
        "ORD-101",
        "Priya Sharma",
        "4321",
        "Out for Delivery",
        0,
        "Vitamin C Serum (30ml)",
        699,
        "Prepaid",
        "BlueDart BD-982103. Expected by 6 PM today.",
    ),
    (
        "ORD-102",
        "Rahul Verma",
        "8890",
        "Delivered",
        14,
        "Hydrating Sunscreen SPF 50",
        499,
        "Prepaid",
        "Delhivery DL-441029. Delivered 14 days ago.",
    ),
    (
        "ORD-103",
        "Ananya Patel",
        "1177",
        "Processing",
        0,
        "Green Tea Face Wash + Toner",
        850,
        "COD",
        "Ordered 3 hours ago.",
    ),
    (
        "ORD-104",
        "Karan Mehta",
        "5602",
        "Delivered",
        3,
        "Night Repair Cream",
        1250,
        "Prepaid",
        "BlueDart BD-982377. Delivered 3 days ago.",
    ),
    (
        "ORD-105",
        "Sneha Iyer",
        "7345",
        "Shipped",
        0,
        "Skincare Gift Box",
        2799,
        "Prepaid",
        "Delhivery DL-441506. Expected in 2 days.",
    ),
    (
        "ORD-106",
        "Imran Khan",
        "2468",
        "Delivered",
        1,
        "Rose Toner (glass bottle)",
        450,
        "COD",
        "BlueDart BD-982410. Delivered yesterday.",
    ),
]


def reset_demo_orders(conn=None):
    should_close = conn is None
    if conn is None:
        conn = get_connection()

    conn.executemany("""
        INSERT INTO orders (
            order_id, customer_name, phone_last4, status,
            days_since_order, product_name, order_value,
            payment_method, notes
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(order_id) DO UPDATE SET
            customer_name = excluded.customer_name,
            phone_last4 = excluded.phone_last4,
            status = excluded.status,
            days_since_order = excluded.days_since_order,
            product_name = excluded.product_name,
            order_value = excluded.order_value,
            payment_method = excluded.payment_method,
            notes = excluded.notes
    """, DEMO_ORDERS)

    if should_close:
        conn.commit()
        conn.close()


def list_demo_orders():
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT order_id, customer_name, phone_last4, status,
                   days_since_order, product_name, order_value,
                   payment_method, notes
            FROM orders
            WHERE order_id IN (
                'ORD-101', 'ORD-102', 'ORD-103',
                'ORD-104', 'ORD-105', 'ORD-106'
            )
            ORDER BY order_id
        """).fetchall()
    return [dict(row) for row in rows]


def init_db():
    with get_connection() as conn:

        # Customer orders
        conn.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                order_id TEXT PRIMARY KEY,
                customer_name TEXT NOT NULL,
                phone_last4 TEXT NOT NULL,
                status TEXT NOT NULL,
                days_since_order INTEGER NOT NULL,
                product_name TEXT NOT NULL,
                order_value INTEGER NOT NULL DEFAULT 0,
                payment_method TEXT NOT NULL DEFAULT '',
                notes TEXT NOT NULL DEFAULT ''
            )
        """)
        existing_columns = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(orders)").fetchall()
        }
        if "order_value" not in existing_columns:
            conn.execute(
                "ALTER TABLE orders ADD COLUMN order_value INTEGER NOT NULL DEFAULT 0"
            )
        if "payment_method" not in existing_columns:
            conn.execute(
                "ALTER TABLE orders ADD COLUMN payment_method TEXT NOT NULL DEFAULT ''"
            )
        if "notes" not in existing_columns:
            conn.execute(
                "ALTER TABLE orders ADD COLUMN notes TEXT NOT NULL DEFAULT ''"
            )

        # Calls
        conn.execute("""
            CREATE TABLE IF NOT EXISTS calls (
                call_id TEXT PRIMARY KEY,
                started_at TEXT DEFAULT CURRENT_TIMESTAMP,
                ended_at TEXT,
                status TEXT DEFAULT 'active',
                language TEXT DEFAULT 'auto',
                summary TEXT DEFAULT '',
                quality_score INTEGER,
                quality_flags TEXT DEFAULT ''
            )
        """)

        # Conversation transcripts
        conn.execute("""
            CREATE TABLE IF NOT EXISTS call_messages (
                message_id INTEGER PRIMARY KEY AUTOINCREMENT,
                call_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(call_id) REFERENCES calls(call_id)
            )
        """)

        # Tool usage history
        conn.execute("""
            CREATE TABLE IF NOT EXISTS tool_events (
                event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                call_id TEXT NOT NULL,
                tool_name TEXT NOT NULL,
                input_summary TEXT DEFAULT '',
                result_summary TEXT DEFAULT '',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(call_id) REFERENCES calls(call_id)
            )
        """)

        # Manager settings
        conn.execute("""
            CREATE TABLE IF NOT EXISTS manager_settings (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                language TEXT DEFAULT 'auto',
                voice_name TEXT DEFAULT 'default',
                speech_rate REAL DEFAULT 1.0,
                tone TEXT DEFAULT 'friendly',
                response_length TEXT DEFAULT 'medium',
                custom_instructions TEXT DEFAULT ''
            )
        """)

        reset_demo_orders(conn)

        # Default manager configuration
        conn.execute("""
            INSERT OR IGNORE INTO manager_settings (id)
            VALUES (1)
        """)


def get_order(order_id):
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM orders WHERE order_id = ?",
            (order_id.upper(),)
        ).fetchone()

    return dict(row) if row else None


def verify_customer(order_id, phone_last4):
    order = get_order(order_id)

    if not order:
        return False

    return order["phone_last4"] == phone_last4


def cancel_order(order_id):
    with get_connection() as conn:
        row = conn.execute(
            "SELECT status FROM orders WHERE order_id = ?",
            (order_id.upper(),)
        ).fetchone()

        if not row:
            return {
                "success": False,
                "message": "Order not found."
            }

        if row["status"] != "Processing":
            return {
                "success": False,
                "message": (
                    "Cancellation is allowed only for "
                    "orders with Processing status."
                )
            }

        conn.execute(
            "UPDATE orders SET status = 'Cancelled' "
            "WHERE order_id = ?",
            (order_id.upper(),)
        )

    return {
        "success": True,
        "message": "Order successfully cancelled."
    }


# Save a conversation message
def add_call_message(call_id, role, content):

    if role not in ["user", "assistant"]:
        raise ValueError("Invalid message role.")

    with get_connection() as conn:

        conn.execute("""
            INSERT OR IGNORE INTO calls (call_id)
            VALUES (?)
        """, (call_id,))

        conn.execute("""
            INSERT INTO call_messages
            (call_id, role, content)
            VALUES (?, ?, ?)
        """, (call_id, role, content))


# Get recent call history
def get_call_history(limit=100):

    with get_connection() as conn:
        rows = conn.execute("""
            SELECT
                c.call_id,
                c.started_at,
                c.ended_at,
                c.status,
                c.language,
                c.summary,
                c.quality_score,
                COUNT(m.message_id) AS message_count
            FROM calls c
            LEFT JOIN call_messages m
                ON c.call_id = m.call_id
            GROUP BY c.call_id
            ORDER BY c.started_at DESC
            LIMIT ?
        """, (limit,)).fetchall()

    return [dict(row) for row in rows]


# Get a complete transcript
def get_call_details(call_id):

    with get_connection() as conn:

        call = conn.execute(
            "SELECT * FROM calls WHERE call_id = ?",
            (call_id,)
        ).fetchone()

        messages = conn.execute("""
            SELECT role, content, created_at
            FROM call_messages
            WHERE call_id = ?
            ORDER BY message_id
        """, (call_id,)).fetchall()

        events = conn.execute("""
            SELECT tool_name, input_summary,
                   result_summary, created_at
            FROM tool_events
            WHERE call_id = ?
            ORDER BY event_id
        """, (call_id,)).fetchall()

    if not call:
        return None

    return {
        "call": dict(call),
        "messages": [dict(row) for row in messages],
        "tool_events": [dict(row) for row in events]
    }


# Update manager settings
def get_manager_settings():

    with get_connection() as conn:
        row = conn.execute("""
            SELECT * FROM manager_settings WHERE id = 1
        """).fetchone()

    return dict(row) if row else None


def save_manager_settings(settings):

    allowed_fields = [
        "language",
        "voice_name",
        "speech_rate",
        "tone",
        "response_length",
        "custom_instructions"
    ]

    values = [settings[field] for field in allowed_fields]

    with get_connection() as conn:
        conn.execute("""
            UPDATE manager_settings
            SET language = ?,
                voice_name = ?,
                speech_rate = ?,
                tone = ?,
                response_length = ?,
                custom_instructions = ?
            WHERE id = 1
        """, values)


# Record backend tool usage
def add_tool_event(
    call_id,
    tool_name,
    input_summary,
    result_summary
):

    with get_connection() as conn:

        conn.execute("""
            INSERT OR IGNORE INTO calls (call_id)
            VALUES (?)
        """, (call_id,))

        conn.execute("""
            INSERT INTO tool_events
            (call_id, tool_name, input_summary, result_summary)
            VALUES (?, ?, ?, ?)
        """, (
            call_id,
            tool_name,
            input_summary,
            result_summary
        ))

# Start a new call
def start_call(call_id, language="auto"):
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO calls (call_id, language, status)
            VALUES (?, ?, 'active')
            """,
            (call_id, language)
        )

# Finish a call
def end_call(call_id, summary=""):

    with get_connection() as conn:
        conn.execute("""
            UPDATE calls
            SET status = 'completed',
                ended_at = CURRENT_TIMESTAMP,
                summary = ?
            WHERE call_id = ?
        """, (summary, call_id))


# Initialize database tables
init_db()

def save_call_quality(call_id, score, flags=""):
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE calls
            SET quality_score = ?, quality_flags = ?
            WHERE call_id = ?
            """,
            (score, flags, call_id)
        )
def evaluate_call_quality(call_id):
    details = get_call_details(call_id)

    if not details:
        return None

    messages = details["messages"]
    score = 100
    flags = []

    user_messages = [
        m for m in messages if m["role"] == "user"
    ]

    assistant_messages = [
        m for m in messages if m["role"] == "assistant"
    ]

    # Check whether Aria responded
    if not assistant_messages:
        score -= 30
        flags.append("No assistant response")

    # Check whether the conversation has content
    if not user_messages:
        score -= 20
        flags.append("No customer message")

    # Check for empty responses
    for message in assistant_messages:
        if not message["content"].strip():
            score -= 10
            flags.append("Empty assistant response")
            break

    # Keep score between 0 and 100
    score = max(0, min(100, score))

    flag_text = "; ".join(flags) if flags else "No basic quality flags"

    save_call_quality(call_id, score, flag_text)

    return {
        "call_id": call_id,
        "quality_score": score,
        "quality_flags": flag_text
    }