import pandas as pd
from datetime import date, datetime
from scripts.utils import (
    trading_days_between, format_currency, contract_month_from_code,
    main_contract_month, nearest_trading_day
)


def test_trading_days_between():
    days = trading_days_between("2025-01-01", "2025-01-10")
    assert isinstance(days, int)
    assert days >= 0 and days <= 10


def test_format_currency():
    assert format_currency(3567.0) == "3567.00"
    assert format_currency(12.5, decimals=1) == "12.5"


def test_contract_month_from_code():
    assert contract_month_from_code("RB2501") == "2025-01"
    assert contract_month_from_code("TA405") == "2024-05"


def test_main_contract_month():
    m = main_contract_month(date(2026, 5, 17))
    assert m in ["01", "05", "09"]


def test_nearest_trading_day_weekday():
    d = nearest_trading_day(date(2026, 5, 18))  # Monday
    assert d.weekday() < 5
