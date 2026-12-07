import math
import sqlite3
import tkinter
from contextlib import closing
from tkinter import messagebox, ttk

import db
from api import fetch_rates
from db import get_saved_rate, init_db, save_rate


class CurrencyConverterApp(tkinter.Tk):
    def __init__(self):
        super().__init__()
        self.title("Кредитный калькулятор и конвертер валют")
        self.geometry("550x650")
        self.monthly_payment = None
        self.create_widgets()
        init_db()
        self.update_db()

    def create_widgets(self):
        frame = ttk.Frame(self, padding=15)
        frame.pack(fill="both", expand=True)

        self.loan_var = tkinter.StringVar()
        self.loan_time_var = tkinter.StringVar()
        self.annual_interest_var = tkinter.StringVar()
        self.base_var = tkinter.StringVar(value="RUB")
        self.target_var = tkinter.StringVar()

        ttk.Label(frame, text="Сумма кредита (руб.):").pack(anchor="w")
        ttk.Entry(frame, textvariable=self.loan_var).pack(fill="x")
        ttk.Label(frame, text="Срок кредита (месяцев):").pack(anchor="w", pady=(10, 0))
        ttk.Entry(frame, textvariable=self.loan_time_var).pack(fill="x")
        ttk.Label(frame, text="Годовая процентная ставка (%):").pack(
            anchor="w", pady=(10, 0)
        )
        ttk.Entry(frame, textvariable=self.annual_interest_var).pack(fill="x")

        ttk.Button(frame, text="Рассчитать кредит", command=self.calculate_loan).pack(
            pady=12
        )
        self.monthly_label = ttk.Label(frame, text="Ежемесячный платёж: —")
        self.monthly_label.pack(anchor="w")
        self.loan_sum_label = ttk.Label(frame, text="Общая сумма платежей: —")
        self.loan_sum_label.pack(anchor="w")
        self.interest_label = ttk.Label(frame, text="Переплата: —")
        self.interest_label.pack(anchor="w")

        ttk.Separator(frame).pack(fill="x", pady=14)
        ttk.Label(frame, text="Исходная валюта: RUB").pack(anchor="w")
        ttk.Label(frame, text="Валюта конвертации:").pack(anchor="w", pady=(10, 0))
        self.target_entry = ttk.Combobox(
            frame, textvariable=self.target_var, state="readonly"
        )
        self.target_entry.pack(fill="x")
        ttk.Button(frame, text="Конвертировать платёж", command=self.convert).pack(
            pady=10
        )
        self.result_label = ttk.Label(frame, text="Результат конвертации: —")
        self.result_label.pack(anchor="w")
        ttk.Button(frame, text="Обновить курсы валют", command=self.update_db).pack(
            pady=12
        )

        ttk.Label(frame, text="Журнал действий:").pack(anchor="w")
        self.log_text = tkinter.Text(frame, height=8, state="disabled")
        self.log_text.pack(fill="both", expand=True)

    def log(self, message: str):
        self.log_text.configure(state="normal")
        self.log_text.insert("end", message + "\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def is_loan_invalid(self, value: float, message: str) -> bool:
        if not math.isfinite(value) or value <= 0:
            messagebox.showerror("Ошибка", message)
            self.log(message)
            return True
        return False

    def calculate_loan(self):
        try:
            loan = float(self.loan_var.get().replace(",", "."))
            months = int(self.loan_time_var.get())
            annual_interest = float(self.annual_interest_var.get().replace(",", "."))
        except ValueError:
            messagebox.showerror("Ошибка", "Введите корректные числовые значения")
            self.log("Некорректные данные кредита")
            return

        if (
            self.is_loan_invalid(loan, "Сумма кредита должна быть больше 0")
            or self.is_loan_invalid(months, "Срок кредита должен быть больше 0")
            or self.is_loan_invalid(
                annual_interest, "Процентная ставка должна быть больше 0"
            )
        ):
            return

        monthly_rate = annual_interest / 1200
        payment = loan * monthly_rate / (1 - (1 + monthly_rate) ** (-months))
        total = payment * months
        interest = total - loan
        self.monthly_payment = payment
        self.monthly_label.config(text=f"Ежемесячный платёж: {payment:.2f} RUB")
        self.loan_sum_label.config(text=f"Общая сумма платежей: {total:.2f} RUB")
        self.interest_label.config(text=f"Переплата: {interest:.2f} RUB")
        self.result_label.config(text="Результат конвертации: —")
        self.log("Кредит рассчитан")

    def convert(self):
        if self.monthly_payment is None:
            messagebox.showerror("Ошибка", "Сначала рассчитайте кредит")
            return
        currency = self.target_var.get()
        try:
            rate = get_saved_rate(currency)
        except sqlite3.Error:
            messagebox.showerror("Ошибка", "Не удалось получить сохранённый курс")
            return
        if rate is None or rate <= 0:
            messagebox.showerror("Ошибка", "Выберите валюту с сохранённым курсом")
            return
        converted = self.monthly_payment / rate
        self.result_label.config(
            text=f"Результат конвертации: {converted:.2f} {currency}"
        )
        self.log(f"Платёж конвертирован в {currency}")

    def update_db(self):
        try:
            rates = fetch_rates()
            for currency, data in rates.items():
                save_rate(data["NumCode"], currency, data["Value"] / data["Nominal"])
            if rates:
                self.log("Курсы валют обновлены")
        except Exception as error:
            self.log(f"Не удалось обновить курсы: {error}")

        with closing(sqlite3.connect(db.DB_NAME)) as connection:
            rows = connection.execute(
                "SELECT target_currency FROM currency_rates ORDER BY target_currency"
            )
            currencies = [row[0] for row in rows]
        self.target_entry["values"] = currencies
        if currencies and self.target_var.get() not in currencies:
            self.target_var.set(currencies[0])


if __name__ == "__main__":
    app = CurrencyConverterApp()
    app.mainloop()
