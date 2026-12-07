import sqlite3
from functools import partial
from unittest.mock import Mock, patch

import pytest

import db
import main
from main import CurrencyConverterApp


@pytest.fixture
def app():
    app = Mock()
    app.monthly_payment = None
    app.loan_var.get.return_value = "100000"
    app.loan_time_var.get.return_value = "12"
    app.annual_interest_var.get.return_value = "12"
    app.target_var.get.return_value = "JPY"
    app.target_entry = {}
    app.is_loan_invalid = partial(CurrencyConverterApp.is_loan_invalid, app)
    return app


@pytest.fixture
def database(tmp_path, monkeypatch):
    path = tmp_path / "rates.sqlite3"
    monkeypatch.setattr(db, "DB_NAME", path)
    db.init_db()
    yield
    path.unlink()


def test_calculate_loan_success(app):
    CurrencyConverterApp.calculate_loan(app)
    assert app.monthly_payment == pytest.approx(8884.87886783416)
    app.monthly_label.config.assert_called_once_with(
        text="Ежемесячный платёж: 8884.88 RUB"
    )
    app.loan_sum_label.config.assert_called_once_with(
        text="Общая сумма платежей: 106618.55 RUB"
    )
    app.interest_label.config.assert_called_once_with(text="Переплата: 6618.55 RUB")


def test_calculate_loan_invalid_loan_amount(app):
    app.loan_var.get.return_value = "-1000"
    with patch.object(main.messagebox, "showerror") as showerror:
        CurrencyConverterApp.calculate_loan(app)
    showerror.assert_called_once_with("Ошибка", "Сумма кредита должна быть больше 0")
    assert app.monthly_payment is None
    app.monthly_label.config.assert_not_called()


def test_convert_success(app):
    app.monthly_payment = 300.0
    with patch.object(main, "get_saved_rate", return_value=0.6) as get_saved_rate:
        CurrencyConverterApp.convert(app)
    get_saved_rate.assert_called_once_with("JPY")
    app.result_label.config.assert_called_once_with(
        text="Результат конвертации: 500.00 JPY"
    )


def test_convert_none_rate(app):
    app.monthly_payment = 300.0
    with (
        patch.object(main, "get_saved_rate", return_value=None),
        patch.object(main.messagebox, "showerror") as showerror,
    ):
        CurrencyConverterApp.convert(app)
    showerror.assert_called_once_with("Ошибка", "Выберите валюту с сохранённым курсом")
    app.result_label.config.assert_not_called()


def test_convert_exception(app):
    app.monthly_payment = 300.0
    with (
        patch.object(
            main, "get_saved_rate", side_effect=sqlite3.OperationalError("offline")
        ),
        patch.object(main.messagebox, "showerror") as showerror,
    ):
        CurrencyConverterApp.convert(app)
    showerror.assert_called_once_with("Ошибка", "Не удалось получить сохранённый курс")
    app.result_label.config.assert_not_called()


def test_update_db_success(app, database):
    rates = {
        "JPY": {"NumCode": "392", "Value": 60.0, "Nominal": 100},
        "EUR": {"NumCode": "978", "Value": 100.0, "Nominal": 1},
    }
    app.target_var.get.return_value = ""
    with patch.object(main, "fetch_rates", return_value=rates):
        CurrencyConverterApp.update_db(app)
    assert db.get_saved_rate("JPY") == pytest.approx(0.6)
    assert db.get_saved_rate("EUR") == 100.0
    assert app.target_entry["values"] == ["EUR", "JPY"]
    app.target_var.set.assert_called_once_with("EUR")
    app.log.assert_called_once_with("Курсы валют обновлены")


def test_update_db_empty_rates(app, database):
    db.save_rate(392, "JPY", 0.6)
    with patch.object(main, "fetch_rates", return_value={}):
        CurrencyConverterApp.update_db(app)
    assert db.get_saved_rate("JPY") == 0.6
    assert app.target_entry["values"] == ["JPY"]
    app.log.assert_not_called()
