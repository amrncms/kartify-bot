# 1) setup_db.py — بدّله كله وشغّله تاني
import sqlite3

conn = sqlite3.connect("orders.db")
cur = conn.cursor()
cur.execute("DROP TABLE IF EXISTS orders")
cur.execute("""
CREATE TABLE orders (
    order_id    TEXT PRIMARY KEY,
    customer_id TEXT,
    status      TEXT,
    eta         TEXT
)
""")
cur.executemany(
    "INSERT INTO orders VALUES (?, ?, ?, ?)",
    [
        ("O1001", "C1", "Out for delivery", "Today"),
        ("O1002", "C1", "Delivered", "Dec 20"),
        ("O1003", "C2", "Processing", "Dec 30"),
        ("O1004", "C1", "Processing", "Jan 2"),
    ],
)
conn.commit()
conn.close()
print("orders.db is ready")