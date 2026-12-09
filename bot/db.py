
import sqlite3
from pathlib import Path
from datetime import datetime, timezone

from .config import DB_PATH, ADMIN_ID


def connect():
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(
        DB_PATH,
        timeout=20,
        isolation_level="DEFERRED"
    )
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA busy_timeout = 20000")
    return conn


def init_db():
    with connect() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            username TEXT,
            chat_id INTEGER NOT NULL,
            kind TEXT NOT NULL
                CHECK(kind IN ('reel', 'profile')),
            instagram_url TEXT NOT NULL,
            quantity INTEGER NOT NULL CHECK(quantity > 0),
            amount INTEGER NOT NULL CHECK(amount > 0),
            transaction_id TEXT NOT NULL,
            payment_status TEXT NOT NULL DEFAULT 'pending'
                CHECK(payment_status IN ('pending', 'verified', 'rejected')),
            order_status TEXT NOT NULL DEFAULT 'pending'
                CHECK(order_status IN ('pending', 'approved', 'rejected')),
            featured INTEGER NOT NULL DEFAULT 0
                CHECK(featured IN (0, 1)),
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            admin_note TEXT
        );

        CREATE UNIQUE INDEX IF NOT EXISTS idx_transaction_id
        ON orders(transaction_id);

        CREATE INDEX IF NOT EXISTS idx_orders_status
        ON orders(order_status, payment_status);

        CREATE INDEX IF NOT EXISTS idx_user_orders
        ON orders(user_id, id DESC);

        CREATE TABLE IF NOT EXISTS support_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            username TEXT,
            message TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS admins (
            user_id INTEGER PRIMARY KEY
        );
        """)

        conn.execute(
            "INSERT OR IGNORE INTO admins(user_id) VALUES (?)",
            (ADMIN_ID,)
        )


def create_order(
    user_id,
    username,
    chat_id,
    kind,
    url,
    quantity,
    amount,
    txn
):
    if kind not in ("reel", "profile"):
        raise ValueError("Invalid promotion type")

    if not isinstance(quantity, int) or quantity <= 0:
        raise ValueError("Invalid quantity")

    if not isinstance(amount, int) or amount <= 0:
        raise ValueError("Invalid amount")

    txn = str(txn).strip()

    if not txn or len(txn) > 150:
        raise ValueError("Invalid transaction reference")

    with connect() as conn:
        cur = conn.execute("""
            INSERT INTO orders (
                user_id, username, chat_id, kind,
                instagram_url, quantity, amount, transaction_id
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            user_id,
            username,
            chat_id,
            kind,
            url,
            quantity,
            amount,
            txn
        ))

        return cur.lastrowid


def get_order(order_id):
    with connect() as conn:
        return conn.execute(
            "SELECT * FROM orders WHERE id = ?",
            (order_id,)
        ).fetchone()


def list_orders(limit=30, status=None):
    limit = max(1, min(int(limit), 100))

    with connect() as conn:
        if status == "pending":
            return conn.execute("""
                SELECT * FROM orders
                WHERE order_status = 'pending'
                ORDER BY id DESC LIMIT ?
            """, (limit,)).fetchall()

        return conn.execute("""
            SELECT * FROM orders
            ORDER BY id DESC LIMIT ?
        """, (limit,)).fetchall()


def user_orders(user_id, limit=10):
    limit = max(1, min(int(limit), 50))

    with connect() as conn:
        return conn.execute("""
            SELECT * FROM orders
            WHERE user_id = ?
            ORDER BY id DESC LIMIT ?
        """, (user_id, limit)).fetchall()


def _update_timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def verify_payment(order_id):
    with connect() as conn:
        cur = conn.execute("""
            UPDATE orders
            SET payment_status = 'verified',
                updated_at = ?
            WHERE id = ?
              AND payment_status = 'pending'
              AND order_status = 'pending'
        """, (_update_timestamp(), order_id))

        return cur.rowcount == 1


def reject_payment(order_id):
    with connect() as conn:
        cur = conn.execute("""
            UPDATE orders
            SET payment_status = 'rejected',
                order_status = 'rejected',
                featured = 0,
                updated_at = ?
            WHERE id = ?
              AND payment_status = 'pending'
              AND order_status = 'pending'
        """, (_update_timestamp(), order_id))

        return cur.rowcount == 1


def approve_order(order_id):
    with connect() as conn:
        cur = conn.execute("""
            UPDATE orders
            SET order_status = 'approved',
                featured = 0,
                updated_at = ?
            WHERE id = ?
              AND payment_status = 'verified'
              AND order_status = 'pending'
        """, (_update_timestamp(), order_id))

        return cur.rowcount == 1


def reject_order(order_id):
    with connect() as conn:
        cur = conn.execute("""
            UPDATE orders
            SET order_status = 'rejected',
                featured = 0,
                updated_at = ?
            WHERE id = ?
              AND order_status = 'pending'
        """, (_update_timestamp(), order_id))

        return cur.rowcount == 1


def toggle_featured(order_id):
    with connect() as conn:
        conn.execute("BEGIN IMMEDIATE")

        order = conn.execute("""
            SELECT kind, order_status, featured
            FROM orders
            WHERE id = ?
        """, (order_id,)).fetchone()

        if not order:
            return None

        if order["kind"] != "profile":
            return None

        if order["order_status"] != "approved":
            return None

        new_value = 0 if order["featured"] else 1

        cur = conn.execute("""
            UPDATE orders
            SET featured = ?, updated_at = ?
            WHERE id = ?
              AND kind = 'profile'
              AND order_status = 'approved'
        """, (new_value, _update_timestamp(), order_id))

        if cur.rowcount != 1:
            return None

        return bool(new_value)


def update_order(order_id, **fields):
    """
    Compatibility helper for older code.
    Only allows safe, explicitly supported fields.
    """
    allowed = {
        "payment_status": ("pending", "verified", "rejected"),
        "order_status": ("pending", "approved", "rejected"),
        "featured": (0, 1),
        "admin_note": None
    }

    clean = {}

    for key, value in fields.items():
        if key not in allowed:
            continue

        choices = allowed[key]

        if choices is not None and value not in choices:
            raise ValueError("Invalid field value")

        clean[key] = value

    if not clean:
        return False

    clean["updated_at"] = _update_timestamp()

    columns = ", ".join(f"{key} = ?" for key in clean)

    with connect() as conn:
        cur = conn.execute(
            f"UPDATE orders SET {columns} WHERE id = ?",
            (*clean.values(), order_id)
        )

        return cur.rowcount == 1


def stats():
    with connect() as conn:
        row = conn.execute("""
            SELECT
                COUNT(*) AS total,
                SUM(
                    CASE WHEN order_status = 'pending'
                    THEN 1 ELSE 0 END
                ) AS pending,
                SUM(
                    CASE WHEN order_status = 'approved'
                    THEN 1 ELSE 0 END
                ) AS approved,
                SUM(
                    CASE WHEN payment_status = 'verified'
                    THEN amount ELSE 0 END
                ) AS verified_revenue
            FROM orders
        """).fetchone()

        return {
            "total": row["total"] or 0,
            "pending": row["pending"] or 0,
            "approved": row["approved"] or 0,
            "verified_revenue": row["verified_revenue"] or 0
        }


def featured_orders(limit=20):
    limit = max(1, min(int(limit), 50))

    with connect() as conn:
        return conn.execute("""
            SELECT * FROM orders
            WHERE kind = 'profile'
              AND featured = 1
              AND order_status = 'approved'
            ORDER BY updated_at DESC
            LIMIT ?
        """, (limit,)).fetchall()


def save_support(user_id, username, message):
    message = str(message).strip()

    if not message or len(message) > 3000:
        raise ValueError("Invalid support message")

    with connect() as conn:
        cur = conn.execute("""
            INSERT INTO support_messages(user_id, username, message)
            VALUES (?, ?, ?)
        """, (user_id, username, message))

        return cur.lastrowid


def list_support(limit=20):
    limit = max(1, min(int(limit), 100))

    with connect() as conn:
        return conn.execute("""
            SELECT * FROM support_messages
            ORDER BY id DESC LIMIT ?
        """, (limit,)).fetchall()
