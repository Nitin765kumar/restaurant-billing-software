import os
import sqlite3
import csv
import json
from datetime import datetime

# --- Paths ---
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(PROJECT_ROOT, "data")
DB_PATH = os.path.join(DATA_DIR, "restaurant.db")
CSV_PATH = os.path.join(DATA_DIR, "sales_report.csv")
JSON_PATH = os.path.join(DATA_DIR, "sample_bills.json")


# --- DB Initialization ---
def init_db(db_path: str = DB_PATH):
    """Initialize database and add missing columns if needed"""
    os.makedirs(DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(db_path)
    c = conn.cursor()

    # sales table
    c.execute(
        """
        CREATE TABLE IF NOT EXISTS sales (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT,
            table_no TEXT,
            payment_mode TEXT,
            subtotal REAL,
            discount_pct REAL,
            gst_applied INTEGER,
            total REAL
        )
        """
    )

    # sale_items table
    c.execute(
        """
        CREATE TABLE IF NOT EXISTS sale_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sale_id INTEGER,
            item TEXT,
            qty INTEGER,
            price REAL,
            FOREIGN KEY(sale_id) REFERENCES sales(id)
        )
        """
    )

    # Ensure backward compatibility: add missing columns if DB is old
    c.execute("PRAGMA table_info(sales)")
    existing_cols = [row[1] for row in c.fetchall()]
    required_cols = ["date", "table_no", "payment_mode",
                     "subtotal", "discount_pct", "gst_applied", "total"]

    for col in required_cols:
        if col not in existing_cols:
            try:
                c.execute(f"ALTER TABLE sales ADD COLUMN {col} TEXT")
                print(f"[DB] Added missing column: {col}")
            except sqlite3.OperationalError:
                pass  # already exists or invalid add

    conn.commit()
    conn.close()


# --- Save Sale into DB ---
def save_sale(db_path: str, bill_meta: dict, cart: dict):
    """Save sale and items into SQLite DB"""
    conn = sqlite3.connect(db_path)
    c = conn.cursor()

    # Check existing columns in sales
    c.execute("PRAGMA table_info(sales)")
    existing_cols = [row[1] for row in c.fetchall()]

    # Default columns and values
    cols = ["date", "table_no", "payment_mode", "subtotal",
            "discount_pct", "gst_applied", "total"]
    values = [
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        bill_meta["table"],
        bill_meta["payment"],
        bill_meta["subtotal"],
        bill_meta["discount_pct"],
        bill_meta["gst_applied"],
        bill_meta["total"],
    ]

    # Handle old `ts` column if it exists
    if "ts" in existing_cols:
        cols.insert(0, "ts")
        values.insert(0, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

    # Insert into sales dynamically
    sql = f"INSERT INTO sales ({','.join(cols)}) VALUES ({','.join(['?']*len(cols))})"
    c.execute(sql, tuple(values))
    sale_id = c.lastrowid

    # Insert sale items
    for item, (qty, price) in cart.items():
        c.execute(
            """
            INSERT INTO sale_items (sale_id, item, qty, price)
            VALUES (?, ?, ?, ?)
            """,
            (sale_id, item, qty, price),
        )

    conn.commit()
    conn.close()


# --- Auto Save to CSV ---
def save_bill_to_csv(bill_meta: dict, cart: dict):
    """Append summary to sales_report.csv"""
    os.makedirs(DATA_DIR, exist_ok=True)
    file_exists = os.path.exists(CSV_PATH)

    with open(CSV_PATH, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(
                ["Date", "Table", "Payment", "Subtotal",
                 "Discount %", "GST", "Total"]
            )
        writer.writerow([
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            bill_meta["table"], bill_meta["payment"],
            bill_meta["subtotal"], bill_meta["discount_pct"],
            bill_meta["gst_applied"], bill_meta["total"]
        ])


# --- Auto Save to JSON ---
def save_bill_to_json(bill_meta: dict, cart: dict):
    """Append full bill (meta + items) to sample_bills.json"""
    os.makedirs(DATA_DIR, exist_ok=True)

    data = []
    if os.path.exists(JSON_PATH):
        with open(JSON_PATH, "r", encoding="utf-8") as f:
            try:
                data = json.load(f)
            except json.JSONDecodeError:
                data = []

    entry = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "bill_meta": bill_meta,
        "items": cart
    }

    data.append(entry)
    with open(JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
