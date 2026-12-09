"""Configuration for futures-quant skill."""
from pathlib import Path
from typing import Optional, Tuple

CACHE_DIR = Path.home() / ".cache" / "futures-quant"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

FUTURES_PRODUCTS = {
    "RB":  {"name": "螺纹钢",     "exchange": "SHFE", "unit": 10},
    "HC":  {"name": "热卷",       "exchange": "SHFE", "unit": 10},
    "CU":  {"name": "沪铜",       "exchange": "SHFE", "unit": 5},
    "AL":  {"name": "沪铝",       "exchange": "SHFE", "unit": 5},
    "ZN":  {"name": "沪锌",       "exchange": "SHFE", "unit": 5},
    "AU":  {"name": "沪金",       "exchange": "SHFE", "unit": 1000},
    "AG":  {"name": "沪银",       "exchange": "SHFE", "unit": 15},
    "BU":  {"name": "沥青",       "exchange": "SHFE", "unit": 10},
    "RU":  {"name": "橡胶",       "exchange": "SHFE", "unit": 10},
    "FU":  {"name": "燃油",       "exchange": "SHFE", "unit": 10},
    "SP":  {"name": "纸浆",       "exchange": "SHFE", "unit": 10},
    "M":   {"name": "豆粕",       "exchange": "DCE",  "unit": 10},
    "Y":   {"name": "豆油",       "exchange": "DCE",  "unit": 10},
    "P":   {"name": "棕榈油",     "exchange": "DCE",  "unit": 10},
    "A":   {"name": "豆一",       "exchange": "DCE",  "unit": 10},
    "J":   {"name": "焦炭",       "exchange": "DCE",  "unit": 100},
    "JM":  {"name": "焦煤",       "exchange": "DCE",  "unit": 60},
    "I":   {"name": "铁矿石",     "exchange": "DCE",  "unit": 100},
    "EG":  {"name": "乙二醇",     "exchange": "DCE",  "unit": 10},
    "PP":  {"name": "聚丙烯",     "exchange": "DCE",  "unit": 5},
    "L":   {"name": "聚乙烯",     "exchange": "DCE",  "unit": 5},
    "TA":  {"name": "PTA",        "exchange": "ZCE",  "unit": 5},
    "MA":  {"name": "甲醇",       "exchange": "ZCE",  "unit": 10},
    "FG":  {"name": "玻璃",       "exchange": "ZCE",  "unit": 20},
    "SA":  {"name": "纯碱",       "exchange": "ZCE",  "unit": 20},
    "SR":  {"name": "白糖",       "exchange": "ZCE",  "unit": 10},
    "CF":  {"name": "棉花",       "exchange": "ZCE",  "unit": 5},
    "RM":  {"name": "菜粕",       "exchange": "ZCE",  "unit": 10},
    "OI":  {"name": "菜油",       "exchange": "ZCE",  "unit": 10},
    "UR":  {"name": "尿素",       "exchange": "ZCE",  "unit": 20},
    "IF":  {"name": "沪深300股指", "exchange": "CFFEX", "unit": 300},
    "IC":  {"name": "中证500股指", "exchange": "CFFEX", "unit": 200},
    "IM":  {"name": "中证1000股指","exchange": "CFFEX", "unit": 200},
    "IH":  {"name": "上证50股指",  "exchange": "CFFEX", "unit": 300},
    "T":   {"name": "10年国债",    "exchange": "CFFEX", "unit": 10000},
    "TS":  {"name": "2年国债",     "exchange": "CFFEX", "unit": 20000},
}

SYMBOL_TO_AKSHARE = {k: k for k in FUTURES_PRODUCTS}

PERIOD_MAP = {
    "1m":   "1",
    "5m":   "5",
    "15m":  "15",
    "30m":  "30",
    "60m":  "60",
    "day":  "daily",
    "week": "weekly",
}

DEFAULT_WATCHLIST = ["RB", "HC", "I", "J", "TA", "MA", "FG", "SA", "AU", "AG"]

RETRY_COUNT = 2
REQUEST_TIMEOUT = 15

# === Tick sizes (minimum price movement) per product ===
TICK_SIZES = {
    # SHFE — 上期所
    "RB": 1,  "HC": 1,  "CU": 10, "AL": 5,  "ZN": 5,
    "AU": 0.02, "AG": 1, "BU": 1,  "RU": 5,  "FU": 1,  "SP": 2,
    # DCE — 大商所
    "M": 1,  "Y": 2,  "P": 2,  "A": 1,  "J": 0.5,
    "JM": 0.5, "I": 0.5, "EG": 1, "PP": 1, "L": 1,
    # ZCE — 郑商所
    "TA": 2, "MA": 1, "FG": 1, "SA": 1, "SR": 1,
    "CF": 5, "RM": 1, "OI": 2, "UR": 1,
    # CFFEX — 中金所
    "IF": 0.2, "IC": 0.2, "IM": 0.2, "IH": 0.2,
    "T": 0.005, "TS": 0.005,
}

# === Fee structures: (type, rate, close_today_multiplier) ===
# type: "perc" = percentage of contract value, "fixed" = fixed CNY per lot
# close_today_mult: how many times the open fee for closing intraday positions
FEE_STRUCTURES = {
    # SHFE
    "RB": ("perc", 0.0001, 1.0),   # 万分之一, no 平今 penalty (as of 2024)
    "HC": ("perc", 0.0001, 1.0),
    "CU": ("perc", 0.00005, 1.0),
    "AL": ("fixed", 3.0, 1.0),
    "ZN": ("fixed", 3.0, 1.0),
    "AU": ("fixed", 10.0, 3.0),     # 平今免收 → multiplier 0, but using 3 for safety
    "AG": ("perc", 0.00005, 1.0),
    "BU": ("perc", 0.0001, 1.0),
    "RU": ("fixed", 3.0, 1.0),
    "FU": ("perc", 0.0001, 0.0),    # 平今免收
    "SP": ("perc", 0.00005, 1.0),
    # DCE
    "M":  ("fixed", 1.5, 1.0),
    "Y":  ("fixed", 2.5, 1.0),
    "P":  ("fixed", 2.5, 1.0),
    "A":  ("fixed", 2.0, 1.0),
    "J":  ("perc", 0.00006, 1.0),
    "JM": ("perc", 0.00006, 1.0),
    "I":  ("perc", 0.00006, 3.0),    # 平今 3×
    "EG": ("fixed", 3.0, 1.0),
    "PP": ("fixed", 3.0, 1.0),
    "L":  ("fixed", 2.0, 1.0),
    # ZCE — mostly fixed
    "TA": ("fixed", 3.0, 1.0),
    "MA": ("fixed", 2.0, 3.0),       # 平今 3×
    "FG": ("fixed", 6.0, 1.0),
    "SA": ("fixed", 3.5, 1.0),
    "SR": ("fixed", 3.0, 1.0),
    "CF": ("fixed", 4.3, 1.0),
    "RM": ("fixed", 1.5, 1.0),
    "OI": ("fixed", 2.0, 1.0),
    "UR": ("fixed", 5.0, 1.0),
    # CFFEX
    "IF": ("perc", 0.000023, 1.0),
    "IC": ("perc", 0.000023, 1.0),
    "IM": ("perc", 0.000023, 1.0),
    "IH": ("perc", 0.000023, 1.0),
    "T":  ("fixed", 3.0, 1.0),
    "TS": ("fixed", 3.0, 1.0),
}

# Default fee rates for products not in FEE_STRUCTURES
DEFAULT_FEE = ("perc", 0.0001, 1.0)

# SimNow CTP connection defaults
SIMNOW_DEFAULT = {
    "broker_id": "9999",
    "user_id": "",
    "password": "",
    "td_front": "tcp://180.168.146.187:10203",
    "md_front": "tcp://180.168.146.187:10213",
    "app_id": "simnow_client_test",
    "auth_code": "0000000000000000",
    "product_info": "",
}

# OpenCTP free gateway
OPENCTP_DEFAULT = {
    "broker_id": "9999",
    "user_id": "",
    "password": "",
    "td_front": "tcp://trading.openctp.cn:30002",
    "md_front": "tcp://openctp.cn:30102",
    "app_id": "openctp",
    "auth_code": "0000000000000000",
    "product_info": "",
}


def parse_symbol(symbol: str) -> Tuple[str, Optional[str]]:
    """Parse a user input symbol into (product_code, full_contract)."""
    s = symbol.upper().strip()
    if s in FUTURES_PRODUCTS:
        return s, None
    for code in sorted(FUTURES_PRODUCTS, key=len, reverse=True):
        if s.startswith(code):
            return code, s
    raise ValueError(f"Unknown symbol: {symbol}")


def get_cache_path(product: str, period: str) -> Path:
    return CACHE_DIR / f"{product}_{period}.parquet"
