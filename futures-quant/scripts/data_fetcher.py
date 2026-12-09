"""Data fetching layer with adapter pattern for futures data sources."""
import logging
import time
from abc import ABC, abstractmethod
from typing import List, Optional

import pandas as pd

from .config import (
    CACHE_DIR, RETRY_COUNT, REQUEST_TIMEOUT,
    parse_symbol, get_cache_path, PERIOD_MAP,
    FUTURES_PRODUCTS,
)

logger = logging.getLogger(__name__)


class FuturesDataAdapter(ABC):
    """Abstract interface for futures market data providers."""

    @abstractmethod
    def get_realtime_quote(self, symbol: str) -> dict:
        """Return real-time quote dict with keys: symbol, price, change_pct,
        volume, open_interest, basis, high, low, open, prev_close."""
        ...

    @abstractmethod
    def get_history(self, symbol: str, period: str = "day",
                    start: Optional[str] = None, end: Optional[str] = None) -> pd.DataFrame:
        """Return OHLCV DataFrame indexed by datetime."""
        ...

    @abstractmethod
    def get_main_contract(self, symbol: str) -> str:
        """Return the current main/dominant contract code."""
        ...

    @abstractmethod
    def get_continuous_contract(self, symbol: str) -> str:
        """Return the continuous contract series identifier."""
        ...

    @abstractmethod
    def get_positions(self, symbol: str) -> pd.DataFrame:
        """Return institutional position rankings."""
        ...

    @abstractmethod
    def get_all_contracts(self, symbol: str) -> List[str]:
        """Return all listed contracts for a product."""
        ...

    @abstractmethod
    def search_symbols(self, keyword: str) -> List[str]:
        """Fuzzy search product codes by keyword. Returns list of codes."""
        ...


class AKShareAdapter(FuturesDataAdapter):
    """AKShare-based implementation for Chinese domestic futures."""

    def __init__(self):
        super().__init__()
        self._spot_df_cache = None
        self._cache_ts = 0

    def get_realtime_quote(self, symbol: str) -> dict:
        product, contract_code = parse_symbol(symbol)
        spots = self._get_spot_data()
        code = contract_code or self.get_main_contract(product)
        row = spots[spots["symbol"] == code]
        # Fallback: try matching by product code
        if row.empty:
            row = spots[spots["symbol"] == product]
        if row.empty:
            return {"symbol": code, "price": 0, "change_pct": 0, "volume": 0,
                    "open_interest": 0, "basis": 0, "error": f"No data for {code}"}
        r = row.iloc[0]
        return {
            "symbol": code, "product": product,
            "price": float(r.get("trade", 0)),
            "open": float(r.get("open", 0)),
            "high": float(r.get("high", 0)),
            "low": float(r.get("low", 0)),
            "prev_close": float(r.get("presettlement", 0)),
            "change_pct": round(float(r.get("pctchange", 0)), 2),
            "volume": int(float(r.get("volume", 0))),
            "open_interest": int(float(r.get("openinterest", 0))),
            "basis": round(float(r.get("basis", 0)), 2),
            "time": str(r.get("updatetime", "")),
        }

    def _get_spot_data(self) -> pd.DataFrame:
        import requests
        if self._spot_df_cache is not None and (time.time() - self._cache_ts) < 30:
            return self._spot_df_cache.copy()
        for attempt in range(RETRY_COUNT + 1):
            try:
                symbol_list = ",".join(f"nf_{code}0" for code in FUTURES_PRODUCTS)
                url = f"https://hq.sinajs.cn/list={symbol_list}"
                headers = {
                    "Referer": "https://vip.stock.finance.sina.com.cn/",
                    "User-Agent": "Mozilla/5.0",
                }
                r = requests.get(url, headers=headers, timeout=REQUEST_TIMEOUT)
                rows = []
                for item in r.text.split(";"):
                    item = item.strip()
                    if not item or "=" not in item:
                        continue
                    name, vals_str = item.split("=", 1)
                    contract = name.replace("var hq_str_nf_", "").replace("0", "")
                    vals = vals_str.replace('"', "").split(",")
                    if len(vals) < 20:
                        continue
                    trade = float(vals[8]) if len(vals) > 8 else 0.0
                    presettle = float(vals[10]) if len(vals) > 10 else 0.0
                    pct = round((trade - presettle) / presettle * 100, 2) if presettle else 0.0
                    rows.append({
                        "symbol": contract,
                        "trade": trade,
                        "open": float(vals[2]) if len(vals) > 2 else 0.0,
                        "high": float(vals[3]) if len(vals) > 3 else 0.0,
                        "low": float(vals[4]) if len(vals) > 4 else 0.0,
                        "prev_close": presettle,
                        "presettlement": presettle,
                        "pctchange": pct,
                        "volume": float(vals[13]) if len(vals) > 13 else 0.0,
                        "openinterest": float(vals[14]) if len(vals) > 14 else 0.0,
                        "basis": 0.0,
                        "updatetime": vals[17] if len(vals) > 17 else "",
                    })
                df = pd.DataFrame(rows)
                self._spot_df_cache = df
                self._cache_ts = time.time()
                return df.copy()
            except Exception as e:
                if attempt < RETRY_COUNT:
                    time.sleep(2)
                else:
                    raise RuntimeError(f"Spot data fetch failed: {e}") from e
        raise RuntimeError("unreachable")

    def get_history(self, symbol: str, period: str = "day",
                    start: Optional[str] = None, end: Optional[str] = None) -> pd.DataFrame:
        product, _ = parse_symbol(symbol)
        cache_path = get_cache_path(product, period)

        if cache_path.exists():
            cached = pd.read_parquet(cache_path)
        else:
            cached = pd.DataFrame()

        for attempt in range(RETRY_COUNT + 1):
            try:
                import requests as req
                import json as _json
                if period in ("1m", "5m", "15m", "30m", "60m"):
                    url = "https://stock2.finance.sina.com.cn/futures/api/jsonp.php/=/InnerFuturesNewService.getFewMinLine"
                    params = {"symbol": f"{product}0", "type": PERIOD_MAP[period]}
                else:
                    url = "https://stock2.finance.sina.com.cn/futures/api/jsonp.php/var%20_V21052021_4_12=/InnerFuturesNewService.getDailyKLine"
                    params = {"symbol": f"{product}0", "type": "2021_4_12"}
                r = req.get(url, params=params, headers={
                    "Referer": "https://vip.stock.finance.sina.com.cn/",
                    "User-Agent": "Mozilla/5.0",
                }, timeout=REQUEST_TIMEOUT)
                raw = _json.loads(r.text.split("=(")[1].split(");")[0])
                if not raw:
                    raise RuntimeError(f"No data returned for {product}")
                df = pd.DataFrame(raw)
                if df.empty:
                    raise RuntimeError(f"No data returned for {product}")
                # Standardize column names for daily data
                if "d" in df.columns:
                    df = df.rename(columns={
                        "d": "date", "o": "open", "h": "high", "l": "low",
                        "c": "close", "v": "volume", "p": "hold", "s": "settle",
                    })
                for col in ["open", "high", "low", "close", "volume", "hold"]:
                    if col in df.columns:
                        df[col] = pd.to_numeric(df[col], errors="coerce")
                if "settle" in df.columns:
                    df["settle"] = pd.to_numeric(df["settle"], errors="coerce")
                date_col = "date" if "date" in df.columns else "datetime"
                df[date_col] = pd.to_datetime(df[date_col])
                df.set_index(date_col, inplace=True)
                df = df.rename(columns={"hold": "open_interest"})
                df.to_parquet(cache_path)
                sliced = self._slice_by_date(df, start, end)
                return sliced
            except Exception as e:
                if attempt < RETRY_COUNT:
                    time.sleep(2)
                else:
                    if not cached.empty:
                        logger.warning(f"History fetch failed, returning cached: {e}")
                        sliced = self._slice_by_date(cached, start, end)
                        return sliced
                    raise RuntimeError(f"History fetch failed for {product}: {e}") from e
        raise RuntimeError("unreachable")

    def _slice_by_date(self, df: pd.DataFrame, start: Optional[str], end: Optional[str]) -> pd.DataFrame:
        if start:
            df = df[df.index >= pd.Timestamp(start)]
        if end:
            df = df[df.index <= pd.Timestamp(end)]
        return df

    def get_main_contract(self, symbol: str) -> str:
        product, _ = parse_symbol(symbol)
        for attempt in range(RETRY_COUNT + 1):
            try:
                import akshare as ak
                df = ak.futures_main_sina(symbol=product)
                if df is not None and not df.empty:
                    if "symbol" in df.columns:
                        return str(df.iloc[-1]["symbol"])
                    return str(df.iloc[-1, 0])
            except Exception as e:
                if attempt < RETRY_COUNT:
                    time.sleep(2)
        return f"{product}9999"

    def get_continuous_contract(self, symbol: str) -> str:
        product, _ = parse_symbol(symbol)
        return f"{product}9999"

    def get_positions(self, symbol: str) -> pd.DataFrame:
        product, _ = parse_symbol(symbol)
        for attempt in range(RETRY_COUNT + 1):
            try:
                import akshare as ak
                today_str = pd.Timestamp.now().strftime("%Y%m%d")
                result = ak.futures_dce_position_rank(date=today_str)
                if isinstance(result, dict) and product in result:
                    df = result[product]
                    if df is not None and not df.empty:
                        return df
            except Exception as e:
                if attempt < RETRY_COUNT:
                    time.sleep(2)
        return pd.DataFrame()

    def get_all_contracts(self, symbol: str) -> List[str]:
        product, _ = parse_symbol(symbol)
        spots = self._get_spot_data()
        matching = spots[spots["symbol"].str.startswith(product, na=False)]
        return sorted(matching["symbol"].unique().tolist())

    def get_min_line(self, symbol: str, date: Optional[str] = None) -> pd.DataFrame:
        """Return intraday 1-minute time series (分时数据).

        Returns DataFrame with columns: time, price, avg_price, volume, open_interest.
        Volume and open_interest are cumulative for the session.
        """
        product, _ = parse_symbol(symbol)
        for attempt in range(RETRY_COUNT + 1):
            try:
                import requests as req
                import json as _json
                url = "https://stock2.finance.sina.com.cn/futures/api/jsonp.php/=/InnerFuturesNewService.getMinLine"
                params = {"symbol": f"{product}0"}
                if date:
                    params["date"] = date
                r = req.get(url, params=params, headers={
                    "Referer": "https://vip.stock.finance.sina.com.cn/",
                    "User-Agent": "Mozilla/5.0",
                }, timeout=REQUEST_TIMEOUT)
                raw = _json.loads(r.text.split("=(")[1].split(");")[0])
                if not raw:
                    raise RuntimeError(f"No min-line data for {product}")
                rows = []
                for item in raw:
                    row = {
                        "time": item[0],
                        "price": float(item[1]),
                        "avg_price": float(item[2]),
                        "volume": int(float(item[3])),
                        "open_interest": int(float(item[4])),
                    }
                    rows.append(row)
                df = pd.DataFrame(rows)
                # Extract date from the first entry's extra field
                if len(raw[0]) >= 7:
                    df.attrs["trade_date"] = raw[0][6]
                return df
            except Exception as e:
                if attempt < RETRY_COUNT:
                    time.sleep(2)
                else:
                    raise RuntimeError(f"Min-line fetch failed for {product}: {e}") from e
        raise RuntimeError("unreachable")

    def search_symbols(self, keyword: str) -> List[str]:
        kw = keyword.lower()
        results = []
        for code, info in FUTURES_PRODUCTS.items():
            if kw in code.lower() or kw in info["name"]:
                results.append(code)
        return results
