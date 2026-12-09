"""Shared utilities for futures-quant skill."""
import pandas as pd
from datetime import date, datetime, timedelta
from typing import Optional


def trading_days_between(start: str, end: str) -> int:
    """Estimate trading days between two date strings."""
    s = pd.Timestamp(start)
    e = pd.Timestamp(end)
    return len(pd.bdate_range(s, e))


def format_currency(value: float, decimals: int = 2) -> str:
    """Format a number as currency string."""
    return f"{value:.{decimals}f}"


def contract_month_from_code(code: str) -> str:
    """Extract YYYY-MM from contract code like RB2501 or TA405."""
    digits = "".join(c for c in code if c.isdigit())
    if len(digits) == 4:
        yy, mm = digits[:2], digits[2:]
        year = 2000 + int(yy)
        return f"{year:04d}-{mm}"
    elif len(digits) == 3:
        y, mm = digits[0], digits[1:]
        year = 2020 + int(y)
        return f"{year:04d}-{mm}"
    return ""


def main_contract_month(ref_date: Optional[date] = None) -> str:
    """Return the likely main contract month (1, 5, or 9) for a given date."""
    if ref_date is None:
        ref_date = date.today()
    m = ref_date.month
    # Chinese futures main contracts roll to 1, 5, 9
    if m <= 2:
        return "05"
    elif m <= 6:
        return "09"
    elif m <= 10:
        return "01"
    else:
        return "05"


def nearest_trading_day(d: Optional[date] = None) -> date:
    """Return the nearest trading day (Mon-Fri)."""
    if d is None:
        d = date.today()
    while d.weekday() >= 5:
        d = d - timedelta(days=1)
    return d
