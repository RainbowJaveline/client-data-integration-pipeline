import os
import sqlite3
from contextlib import contextmanager
# Where the database file lives. Reads an environment variable so tests can
# point somewhere else; falls back to "pipeline.db" in the current folder.
DB_PATH = os.environ.get("PIPELINE_DB","pipeline.db")

# Triple-quoted string = multi-line text. IF NOT EXISTS makes it safe to run
# on every startup (it won't wipe or fail if tables already exist).
SCHEMA = """
CREATE TABLE IF NOT EXISTS uploads(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    filename TEXT, file_type TEXT,
    total_rows INTEGER , loaded_rows INTEGER,
    rejected_rows INTEGER , duplicate_rows INTEGER,
    uploaded_at TEXT DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS records(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id TEXT NOT NULL,
    sku TEXT NOT NULL ,
    order_date TEXT ,
    platform TEXT ,
    quantity INTEGER,
    price REAL,
    city TEXT,
    upload_id INTEGER REFERENCES uploads(id),
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (order_id , sku)
    );

    CREATE TABLE IF NOT EXISTS errors(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    upload_id INTEGER REFERENCES uploads(id),
    row_number INTEGER,
    field TEXT,
    error_type TEXT,
    raw_value TEXT,
    message TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
"""

# ":name" are named placeholders: values are passed separately, never pasted
# into the SQL text. ON CONFLICT ... DO UPDATE is the "upsert": if a row with
# the same (order_id, sku) exists, update it instead of failing or duplicating.
UPSERT_SQL = """
INSERT INTO records (order_id, sku, order_date, platform, quantity, price, city, upload_id)
VALUES (:order_id, :sku, :order_date, :platform, :quantity, :price, :city, :upload_id)
ON CONFLICT(order_id, sku) DO UPDATE SET
  order_date = excluded.order_date,
  platform   = excluded.platform,
  quantity   = excluded.quantity,
  price      = excluded.price,
  city       = excluded.city,
  upload_id  = excluded.upload_id,
  updated_at = CURRENT_TIMESTAMP
"""  # "excluded" = the new row we tried to insert

ERROR_SQL = """
INSERT INTO errors (upload_id, row_number, field, error_type, raw_value, message)
VALUES (:upload_id, :row_number, :field, :error_type, :raw_value, :message)
"""


@contextmanager
def connect():
    """Open connection , commit if the block succeeds , roll back if it fails."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row # rows behave like dicts (row["sku"])
    conn.execute("PRAGMA foreign_keys = ON") # SQLite ignores foreign keys unless told
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def init_db():
    with connect() as conn:
        conn.executescript(SCHEMA)

def save_upload(filename , file_type , valid , errors , stats):
    """Write the upload summary , clean rows , and errors in ONE transaction."""
    with connect() as conn:
        curr = conn.execute(
            "INSERT INTO uploads (filename , file_type , total_rows , loaded_rows,"
            " rejected_rows, duplicate_rows) VALUES (?, ?, ?, ?, ?, ?)",
            (filename,file_type,stats["total"],stats["loaded"],
             stats["rejected"], stats["duplicates"]),
        )
        upload_id = curr.lastrowid #the id sqlite just generated
        # {**row, "upload_id": ...} = copy the dict and add one key
        conn.executemany(UPSERT_SQL, [{**row,"upload_id": upload_id} for row in valid])
        conn.executemany(ERROR_SQL, [{**err,"upload_id": upload_id} for err in errors])
        return upload_id

def fetch_records(limit , offset , platform=None , city=None):
    sql = "SELECT * FROM records WHERE 1=1"
    params = []
    if platform:
        sql += " AND platform = ? COLLATE NOCASE"
        params.append(platform)
    if city:
        sql += " AND city = ? COLLATE NOCASE"
        params.append(city)
    sql+= " ORDER BY id LIMIT ? OFFSET ?"
    params += [limit , offset]
    with connect() as conn:
        return [dict(r) for r in conn.execute(sql,params).fetchall()]


def fetch_errors(upload_id=None):
    sql= "SELECT * FROM errors"
    params = []
    if upload_id is not None:
        sql += " WHERE upload_id = ?"
        params.append(upload_id)
    sql += " ORDER BY id"
    with connect() as conn:
        return [dict(r) for r in conn.execute(sql,params).fetchall()]
