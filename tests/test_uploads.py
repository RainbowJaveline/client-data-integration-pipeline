import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import app

SAMPLES = Path(__file__).parent.parent / "sample_data"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    db.init_db()
    return TestClient(app)


def upload(client, name="messy_orders.csv"):
    with open(SAMPLES / name, "rb") as f:
        return client.post("/upload", files={"file": (name, f)})


def test_exact_counts(client):
    body = upload(client).json()
    assert (body["total"], body["loaded"], body["rejected"], body["duplicates"]) == (12, 6, 5, 1)


def test_json_counts(client):
    body = upload(client, "messy_orders.json").json()
    assert (body["total"], body["loaded"], body["rejected"], body["duplicates"]) == (4, 2, 2, 0)


def test_reupload_creates_no_duplicates(client):
    upload(client)
    upload(client)
    assert len(client.get("/records?limit=500").json()) == 6


def test_errors_explain_rejections(client):
    upload_id = upload(client).json()["upload_id"]
    errors = client.get(f"/errors?upload_id={upload_id}").json()
    assert len(errors) == 6
    bad_date = next(e for e in errors if e["row_number"] == 5)
    assert (bad_date["field"], bad_date["error_type"], bad_date["raw_value"]) == (
        "order_date", "invalid_format", "soon")


def test_error_messages_and_types(client):
    upload_id = upload(client).json()["upload_id"]
    errors = client.get(f"/errors?upload_id={upload_id}").json()
    duplicate = next(e for e in errors if e["row_number"] == 8)
    assert duplicate["error_type"] == "duplicate"
    assert duplicate["message"] == "duplicate of row 1"
    negative = next(e for e in errors if e["row_number"] == 11)
    assert negative["message"] == "quantity cannot be negative: '-2'"


def test_crash_leaves_nothing_half_loaded(client, monkeypatch):
    monkeypatch.setattr(db, "ERROR_SQL", "INSERT INTO table_that_does_not_exist VALUES (1)")
    with pytest.raises(sqlite3.OperationalError):
        upload(client)
    assert db.fetch_records(500, 0) == []


def test_bad_files_get_400(client):
    assert client.post("/upload", files={"file": ("a.txt", b"hi")}).status_code == 400
    assert client.post("/upload", files={"file": ("a.json", b"{oops")}).status_code == 400
    assert client.post("/upload", files={"file": ("a.csv", b"")}).status_code == 400