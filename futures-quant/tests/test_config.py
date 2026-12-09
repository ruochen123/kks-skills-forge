import pytest
from scripts.config import (
    FUTURES_PRODUCTS, PERIOD_MAP, SYMBOL_TO_AKSHARE,
    parse_symbol, get_cache_path, DEFAULT_WATCHLIST
)

def test_futures_products_has_rb():
    assert "RB" in FUTURES_PRODUCTS
    assert FUTURES_PRODUCTS["RB"]["exchange"] == "SHFE"
    assert "螺纹钢" in FUTURES_PRODUCTS["RB"]["name"]

def test_period_map_keys():
    for key in ["1m", "5m", "15m", "30m", "60m", "day", "week"]:
        assert key in PERIOD_MAP

def test_parse_symbol_standard():
    product, contract = parse_symbol("RB2501")
    assert product == "RB"
    assert contract == "RB2501"

def test_parse_symbol_product_only():
    product, contract = parse_symbol("RB")
    assert product == "RB"
    assert contract is None

def test_parse_symbol_lowercase():
    product, contract = parse_symbol("rb2501")
    assert product == "RB"
    assert contract == "RB2501"

def test_symbol_to_akshare():
    assert SYMBOL_TO_AKSHARE["RB"] == "RB"

def test_get_cache_path():
    path = get_cache_path("RB", "day")
    assert "futures-quant" in str(path)
    assert str(path).endswith("RB_day.parquet")

def test_parse_symbol_prefix_ambiguity():
    # JM (焦煤) should match before J (焦炭)
    product, contract = parse_symbol("JM2501")
    assert product == "JM"
    assert contract == "JM2501"
    # TS (2年国债) should match before T (10年国债)
    product, contract = parse_symbol("TS2501")
    assert product == "TS"
    assert contract == "TS2501"

def test_default_watchlist_not_empty():
    assert len(DEFAULT_WATCHLIST) > 0
    assert all(isinstance(s, str) for s in DEFAULT_WATCHLIST)
