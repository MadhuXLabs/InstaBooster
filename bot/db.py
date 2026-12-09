import sqlite3
from pathlib import Path
from .config import DB_PATH, ADMIN_ID

def connect():
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=20)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn

def init_db():
    with connect() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            username TEXT,
            chat_id INTEGER NOT NULL,
            kind TEXT NOT NULL CHECK(kind IN ('reel','profile')),
            instagram_url TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            amount INTEGER NOT NULL,
            transaction_id TEXT NOT NULL,
            payment_status TEXT NOT NULL DEFAULT 'pending'
                CHECK(payment_status IN ('pending','verified','rejected')),
            order_status TEXT NOT NULL DEFAULT 'pending'
                CHECK(order_status IN ('pending','approved','rejected')),
            featured INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            admin_note TEXT
        );
        CREATE UNIQUE INDEX IF NOT EXISTS idx_transaction_id
        ON orders(transaction_id);
        CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(order_status, payment_status);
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
        c.execute("INSERT OR IGNORE INTO admins(user_id) VALUES (?)", (ADMIN_ID,))

def create_order(user_id, username, chat_id, kind, url, quantity, amount, txn):
    with connect() as c:
        cur = c.execute("""
            INSERT INTO orders(user_id, username, chat_id, kind, instagram_url,
                quantity, amount, transaction_id)
            VALUES(?,?,?,?,?,?,?,?)
        """, (user_id, username, chat_id, kind, url, quantity, amount, txn))
        return cur.lastrowid

def get_order(order_id):
    with connect() as c:
        return c.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()

def list_orders(limit=30, status=None):
    with connect() as c:
        if status == "pending":
            return c.execute("""SELECT * FROM orders WHERE order_status='pending'
                ORDER BY id DESC LIMIT ?""", (limit,)).fetchall()
        return c.execute("SELECT * FROM orders ORDER BY id DESC LIMIT ?", (limit,)).fetchall()

def user_orders(user_id, limit=10):
    with connect() as c:
        return c.execute("SELECT * FROM orders WHERE user_id=? ORDER BY id DESC LIMIT ?",
                         (user_id, limit)).fetchall()

def update_order(order_id, **fields):
    allowed = {"payment_status", "order_status", "featured", "admin_note"}
    fields = {k:v for k,v in fields.items() if k in allowed}
    if not fields:
        return
    fields["updated_at"] = __import__("datetime").datetime.utcnow().isoformat(timespec="seconds")
    sql = ", ".join(f"{k}=?" for k in fields)
    with connect() as c:
        c.execute(f"UPDATE orders SET {sql} WHERE id=?", (*fields.values(), order_id))

def stats():
    with connect() as c:
        row = c.execute("""
            SELECT COUNT(*) total,
              SUM(CASE WHEN order_status='pending' THEN 1 ELSE 0 END) pending,
              SUM(CASE WHEN order_status='approved' THEN 1 ELSE 0 END) approved,
              SUM(CASE WHEN payment_status='verified' THEN amount ELSE 0 END) verified_revenue
            FROM orders
        """).fetchone()
        return dict(row)

def featured_orders(limit=20):
    with connect() as c:
        return c.execute("""SELECT * FROM orders WHERE kind='profile'
            AND featured=1 AND order_status='approved'
            ORDER BY updated_at DESC LIMIT ?""", (limit,)).fetchall()

def save_support(user_id, username, message):
    with connect() as c:
        cur = c.execute("INSERT INTO support_messages(user_id,username,message) VALUES(?,?,?)",
                        (user_id, username, message))
        return cur.lastrowid

def list_support(limit=20):
    with connect() as c:
        return c.execute("SELECT * FROM support_messages ORDER BY id DESC LIMIT ?",
                         (limit,)).fetchall()
