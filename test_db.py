import sqlite3
from contextlib import closing
from datetime import datetime
from unittest.mock import patch

import pytest

import db


@pytest.fixture
def database(tmp_path, monkeypatch):
    path = tmp_path / "rates.sqlite3"
    monkeypatch.setattr(db, "DB_NAME", path)
    db.init_db()
    yield path
    path.unlink()


def read_rows(database):
    with closing(sqlite3.connect(database)) as connection:
        return connection.execute(
            "SELECT id, target_currency, rate, updated_at FROM currency_rates ORDER BY id"
        ).fetchall()


def test_init_db_creates_table(database):
    db.init_db()
    with closing(sqlite3.connect(database)) as connection:
        columns = connection.execute("PRAGMA table_info(currency_rates)").fetchall()
    assert [column[1] for column in columns] == [
        "id",
        "target_currency",
        "rate",
        "updated_at",
    ]


def test_save_rate_new_record(database):
    db.save_rate(840, "USD", 91.25)
    (row,) = read_rows(database)
    assert row[:3] == (840, "USD", 91.25)


def test_save_rate_update_existing(database):
    db.save_rate(840, "USD", 91.25)
    db.save_rate(840, "USD", 92.5)
    (row,) = read_rows(database)
    assert row[:3] == (840, "USD", 92.5)


def test_save_rate_date_format(database):
    before = datetime.now().replace(microsecond=0)
    db.save_rate(840, "USD", 90.0)
    after = datetime.now().replace(microsecond=0)
    (row,) = read_rows(database)
    timestamp = datetime.strptime(row[3], "%Y-%m-%dT%H:%M:%S")
    assert before <= timestamp <= after


def test_save_rate_multiple_currencies(database):
    db.save_rate(978, "EUR", 100.0)
    db.save_rate(840, "USD", 91.25)
    assert [row[:3] for row in read_rows(database)] == [
        (840, "USD", 91.25),
        (978, "EUR", 100.0),
    ]


def test_save_rate_edge_cases(database):
    db.save_rate(1, "ZERO", 0.0)
    db.save_rate(2, "SMALL", 0.000001)
    db.save_rate(3, "LARGE", 1_000_000_000.0)
    assert [row[2] for row in read_rows(database)] == [0.0, 0.000001, 1_000_000_000.0]


def test_save_rate_database_connection_error(database):
    with patch.object(
        db.sqlite3, "connect", side_effect=sqlite3.OperationalError("offline")
    ):
        with pytest.raises(sqlite3.OperationalError, match="offline"):
            db.save_rate(840, "USD", 91.25)
    assert read_rows(database) == []


def test_save_rate_commit_error(database):
    class FailingCommit(sqlite3.Connection):
        def commit(self):
            raise sqlite3.OperationalError("commit failed")

    connect = sqlite3.connect
    db.save_rate(840, "USD", 91.25)
    with patch.object(
        db.sqlite3, "connect", return_value=connect(database, factory=FailingCommit)
    ):
        with pytest.raises(sqlite3.OperationalError, match="commit failed"):
            db.save_rate(840, "USD", 92.5)
    (row,) = read_rows(database)
    assert row[:3] == (840, "USD", 91.25)


def test_save_rate_parameter_types(database):
    db.save_rate(392, "JPY", 0.6125)
    (row,) = read_rows(database)
    assert tuple(type(value) for value in row) == (int, str, float, str)
    with pytest.raises(sqlite3.IntegrityError):
        db.save_rate("invalid", "USD", 91.25)
    assert len(read_rows(database)) == 1


def test_save_rate_sql_injection_protection(database):
    currency = "CBR's SELECT rate"
    db.save_rate(840, "USD", 91.25)
    db.save_rate(1, currency, 1.5)
    assert [row[:3] for row in read_rows(database)] == [
        (1, currency, 1.5),
        (840, "USD", 91.25),
    ]


def test_get_saved_rate_success(database):
    db.save_rate(840, "USD", 91.25)
    assert db.get_saved_rate("USD") == 91.25


def test_get_saved_rate_default_currency(database):
    db.save_rate(840, "USD", 91.25)
    assert db.get_saved_rate("RUB") is None
    db.save_rate(643, "RUB", 1.0)
    assert db.get_saved_rate("RUB") == 1.0


def test_get_saved_rate_nonexistent_currency(database):
    db.save_rate(840, "USD", 91.25)
    assert db.get_saved_rate("JPY") is None


def test_get_saved_rate_empty_database(database):
    assert db.get_saved_rate("USD") is None


def test_get_saved_rate_multiple_currencies(database):
    db.save_rate(840, "USD", 91.25)
    db.save_rate(978, "EUR", 100.0)
    assert db.get_saved_rate("USD") == 91.25
    assert db.get_saved_rate("EUR") == 100.0


def test_get_saved_rate_case_sensitivity(database):
    db.save_rate(840, "USD", 91.25)
    assert db.get_saved_rate("usd") is None
    assert db.get_saved_rate("USD") == 91.25


def test_get_saved_rate_sql_injection_protection(database):
    db.save_rate(840, "USD", 91.25)
    currency = "CBR's SELECT rate"
    assert db.get_saved_rate(currency) is None
    db.save_rate(1, currency, 1.5)
    assert db.get_saved_rate(currency) == 1.5
    assert db.get_saved_rate("USD") == 91.25


def test_get_saved_rate_database_connection_error(database):
    with patch.object(
        db.sqlite3, "connect", side_effect=sqlite3.OperationalError("offline")
    ):
        with pytest.raises(sqlite3.OperationalError, match="offline"):
            db.get_saved_rate("USD")
