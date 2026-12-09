import pytest
import pandas as pd
from scripts.data_fetcher import FuturesDataAdapter, AKShareAdapter


class MockAdapter(FuturesDataAdapter):
    """Minimal mock implementation for interface testing."""
    def __init__(self):
        super().__init__()
        self._cache = {}

    def get_realtime_quote(self, symbol):
        return {"symbol": symbol, "price": 3567.0, "change_pct": 1.23,
                "volume": 500000, "open_interest": 200000, "basis": -15.0}

    def get_history(self, symbol, period="day", start=None, end=None):
        return pd.DataFrame({
            "open": [3550, 3560, 3570],
            "high": [3570, 3580, 3585],
            "low":  [3540, 3550, 3560],
            "close":[3560, 3570, 3567],
            "volume": [100000, 120000, 110000],
        }, index=pd.DatetimeIndex(pd.date_range("2025-01-01", periods=3)))

    def get_main_contract(self, symbol):
        return f"{symbol}2501"

    def get_continuous_contract(self, symbol):
        return f"{symbol}9999"

    def get_positions(self, symbol):
        return pd.DataFrame({"rank": [1,2,3], "broker": ["A","B","C"],
                             "long": [5000,4000,3000], "short": [3000,4500,2000]})

    def get_all_contracts(self, symbol):
        return [f"{symbol}2501", f"{symbol}2505", f"{symbol}2509"]

    def search_symbols(self, keyword):
        return ["RB", "HC", "BU"]


def test_adapter_get_realtime_quote():
    adapter = MockAdapter()
    result = adapter.get_realtime_quote("RB")
    assert result["symbol"] == "RB"
    assert "price" in result

def test_adapter_get_history_returns_dataframe():
    adapter = MockAdapter()
    df = adapter.get_history("RB")
    assert isinstance(df, pd.DataFrame)
    assert len(df) == 3
    assert "close" in df.columns

def test_adapter_get_main_contract():
    adapter = MockAdapter()
    assert adapter.get_main_contract("RB") == "RB2501"

def test_adapter_search_symbols():
    adapter = MockAdapter()
    results = adapter.search_symbols("螺纹")
    assert isinstance(results, list)

def test_akshare_adapter_exists():
    adapter = AKShareAdapter()
    assert isinstance(adapter, FuturesDataAdapter)

def test_adapter_not_implemented():
    with pytest.raises(TypeError):
        FuturesDataAdapter()  # ABC with abstract methods cannot be instantiated
