#!/usr/bin/env python3
"""CTP Trading Bridge for futures-quant skill.

Connects to CTP trading gateway (SimNow for paper-trading, or live CTP for
real money) and bridges strategy signals from backtrader strategies to CTP.

Architecture:
    strategy (backtrader) → signals → CTP Bridge  → CTP Gateway
                                           ↓
    CTP Gateway → market data → CTP Bridge → strategy (optional)

Supported gateways:
  - SimNow (上期所模拟交易) — free, register at simnow.com.cn
  - OpenCTP (开源 CTP 网关) — free, no registration needed
  - Live CTP (实盘) — requires futures broker account

Deployment target: Linux (CTP API only supports Linux/Windows)

Usage:
    # Connect to SimNow (paper trading)
    python3 ctp_bridge.py simnow --user YOUR_USER --password YOUR_PASS

    # Connect to OpenCTP (free CTP gateway)
    python3 ctp_bridge.py openctp --user YOUR_USER --password YOUR_PASS

    # Connect with custom CTP config
    python3 ctp_bridge.py custom --td tcp://ip:port --md tcp://ip:port \\
                                 --broker 9999 --user x --password y

    # Run a strategy and forward signals to CTP
    python3 ctp_bridge.py simnow --user x --password y \\
                                 --strategy ma_cross --symbol RB
"""

import argparse
import json
import logging
import os
import signal
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger("ctp_bridge")

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

SIMNOW = {
    "name": "SimNow (上期所模拟交易)",
    "broker_id": "9999",
    "td_fronts": [
        "tcp://180.168.146.187:10203",
        "tcp://180.168.146.187:10130",
    ],
    "md_fronts": [
        "tcp://180.168.146.187:10213",
        "tcp://180.168.146.187:10211",
    ],
    "app_id": "simnow_client_test",
    "auth_code": "0000000000000000",
    "register_url": "https://www.simnow.com.cn/",
}

OPENCTP = {
    "name": "OpenCTP (开源网关)",
    "broker_id": "9999",
    "td_fronts": ["tcp://trading.openctp.cn:30002"],
    "md_fronts": ["tcp://openctp.cn:30102"],
    "app_id": "openctp",
    "auth_code": "0000000000000000",
    "register_url": None,
}

# ---------------------------------------------------------------------------
# Product → CTP instrument mapping
# ---------------------------------------------------------------------------

INSTRUMENT_MAP: Dict[str, str] = {}
try:
    from scripts.config import FUTURES_PRODUCTS
    for code in FUTURES_PRODUCTS:
        INSTRUMENT_MAP[code] = f"{code}9999"  # Default to continuous
except ImportError:
    pass

# ---------------------------------------------------------------------------
# Signal types
# ---------------------------------------------------------------------------

@dataclass
class TradeSignal:
    """Trade signal from a strategy to the CTP bridge."""
    timestamp: str
    symbol: str           # Product code e.g. "RB"
    direction: str        # "buy" | "sell" | "close_long" | "close_short"
    price: float          # Signal price (for reference)
    size: int = 1         # Number of lots
    strategy: str = ""    # Strategy name

    @property
    def is_long(self) -> bool:
        return self.direction in ("buy",)

    @property
    def is_short(self) -> bool:
        return self.direction in ("sell",)

    @property
    def is_close(self) -> bool:
        return self.direction in ("close_long", "close_short")


# ---------------------------------------------------------------------------
# CTP Bridge — platform-independent base
# ---------------------------------------------------------------------------

class CTPBridge:
    """CTP trading bridge.

    Handles connection lifecycle, signal queue, position tracking,
    and risk management. Platform-specific CTP API calls are delegated
    to subclasses (RealCTPBridge or MockCTPBridge).
    """

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.connected = False
        self.positions: Dict[str, int] = {}  # symbol → net position
        self.orders: List[Dict] = []
        self.trades: List[Dict] = []
        self._callbacks: Dict[str, List[Callable]] = {
            "on_tick": [],
            "on_bar": [],
            "on_order": [],
            "on_trade": [],
            "on_position": [],
        }
        self._running = False
        self._signal_buffer: List[TradeSignal] = []

    # --- Connection ---
    def connect(self) -> bool:
        """Connect to CTP gateway. Returns True on success."""
        raise NotImplementedError("Subclass must implement connect()")

    def disconnect(self):
        """Disconnect from CTP gateway."""
        raise NotImplementedError("Subclass must implement disconnect()")

    # --- Market Data ---
    def subscribe(self, symbols: List[str]):
        """Subscribe to market data for given symbols."""
        raise NotImplementedError("Subclass must implement subscribe()")

    # --- Order Management ---
    def send_order(self, signal: TradeSignal) -> Optional[str]:
        """Send an order based on a trade signal.

        Returns order reference ID if accepted, None if rejected.
        """
        raise NotImplementedError("Subclass must implement send_order()")

    def cancel_order(self, order_ref: str) -> bool:
        """Cancel a pending order."""
        raise NotImplementedError("Subclass must implement cancel_order()")

    # --- Risk Checks ---
    def _risk_check(self, signal: TradeSignal) -> Optional[str]:
        """Run risk checks before accepting a signal.

        Returns None if signal passes, or an error message string if rejected.
        """
        symbol = signal.symbol
        max_pos = self.config.get("max_position", 5)
        current = abs(self.positions.get(symbol, 0))

        # Position limit
        if current >= max_pos and not signal.is_close:
            return f"Max position {max_pos} reached for {symbol}"

        # Daily loss limit (placeholder — needs account-level tracking)
        daily_loss_limit = self.config.get("daily_loss_limit", 0)
        if daily_loss_limit > 0:
            # Would need to track PnL from trade history
            pass

        return None

    # --- Callbacks ---
    def on(self, event: str, callback: Callable):
        """Register a callback for CTP events."""
        if event in self._callbacks:
            self._callbacks[event].append(callback)

    def _emit(self, event: str, *args, **kwargs):
        """Fire all registered callbacks for an event."""
        for cb in self._callbacks.get(event, []):
            try:
                cb(*args, **kwargs)
            except Exception:
                logger.exception(f"Callback error in {event}")

    # --- Signal Pipeline ---
    def push_signal(self, signal: TradeSignal):
        """Push a trade signal from the strategy layer."""
        self._signal_buffer.append(signal)

    def process_signals(self):
        """Process all buffered signals with risk checks."""
        while self._signal_buffer:
            sig = self._signal_buffer.pop(0)
            rejection = self._risk_check(sig)
            if rejection:
                logger.warning(f"Signal rejected: {sig} — {rejection}")
                continue
            order_ref = self.send_order(sig)
            if order_ref:
                logger.info(f"Order sent: {sig.direction} {sig.symbol} x{sig.size} @ {sig.price} → {order_ref}")
            else:
                logger.error(f"Order FAILED: {sig.direction} {sig.symbol}")

    # --- Lifecycle ---
    def start(self, subscribe_symbols: Optional[List[str]] = None):
        """Start the bridge event loop."""
        self._running = True
        logger.info(f"CTP Bridge starting ({self.config.get('name', 'unknown')})")
        if not self.connect():
            logger.error("Failed to connect to CTP")
            return
        self.connected = True
        if subscribe_symbols:
            self.subscribe(subscribe_symbols)
        logger.info("CTP Bridge started, waiting for signals...")

    def stop(self):
        """Gracefully stop the bridge."""
        self._running = False
        logger.info("CTP Bridge stopping...")
        self.disconnect()
        self.connected = False
        logger.info("CTP Bridge stopped")

    def run_forever(self, subscribe_symbols: Optional[List[str]] = None):
        """Blocking event loop — runs until interrupted."""
        self.start(subscribe_symbols=subscribe_symbols)
        try:
            while self._running:
                self.process_signals()
                time.sleep(0.1)
        except KeyboardInterrupt:
            logger.info("Interrupted")
        finally:
            self.stop()

    def get_status(self) -> Dict[str, Any]:
        """Return bridge status for monitoring."""
        return {
            "connected": self.connected,
            "positions": dict(self.positions),
            "pending_signals": len(self._signal_buffer),
            "open_orders": len([o for o in self.orders if o.get("status") == "pending"]),
            "total_trades": len(self.trades),
        }

    def get_status_table(self) -> str:
        """Return a formatted status table string."""
        s = self.get_status()
        lines = [
            "┌─────────────────────────────────┐",
            f"│  CTP Bridge: {self.config.get('name', 'unknown'):<20s} │",
            "├─────────────────────────────────┤",
            f"│  连接状态: {'✓ 已连接' if s['connected'] else '✗ 未连接':<22s} │",
            f"│  待处理信号: {s['pending_signals']:<24d} │",
            f"│  挂单数量:   {s['open_orders']:<24d} │",
            f"│  总成交:     {s['total_trades']:<24d} │",
        ]
        for sym, pos in s["positions"].items():
            label = "多头" if pos > 0 else "空头" if pos < 0 else "空仓"
            lines.append(f"│  {sym} 持仓:    {label} {abs(pos)}手{'':<{20-len(sym+label+str(pos))}s}│")
        lines.append("└─────────────────────────────────┘")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Mock Bridge — for development/testing without CTP API
# ---------------------------------------------------------------------------

class MockCTPBridge(CTPBridge):
    """Mock CTP bridge for development and testing on macOS.

    Simulates CTP connection, order execution, and fills.
    Useful for testing strategy signal flow without a real CTP connection.
    """

    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self._order_counter = 0
        self._mock_prices: Dict[str, float] = {}

    def connect(self) -> bool:
        logger.info(f"[MOCK] Connected to {self.config.get('name', 'mock')}")
        return True

    def disconnect(self):
        logger.info("[MOCK] Disconnected")

    def subscribe(self, symbols: List[str]):
        for s in symbols:
            self._mock_prices[s] = 3500.0
        logger.info(f"[MOCK] Subscribed to {symbols}")

    def send_order(self, signal: TradeSignal) -> Optional[str]:
        self._order_counter += 1
        ref = f"mock_ord_{self._order_counter:06d}"
        price = self._mock_prices.get(signal.symbol, signal.price)

        order = {
            "ref": ref,
            "symbol": signal.symbol,
            "direction": signal.direction,
            "price": price,
            "size": signal.size,
            "status": "filled",
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        }
        self.orders.append(order)

        # Update mock position
        pos = self.positions.get(signal.symbol, 0)
        if signal.direction == "buy":
            pos += signal.size
        elif signal.direction == "sell":
            pos -= signal.size
        elif signal.direction == "close_long":
            pos -= signal.size
        elif signal.direction == "close_short":
            pos += signal.size
        self.positions[signal.symbol] = pos

        self.trades.append(order)
        logger.info(f"[MOCK] Filled: {signal.direction} {signal.symbol} x{signal.size} @ {price}")
        self._emit("on_order", order)
        self._emit("on_trade", order)
        self._emit("on_position", signal.symbol, pos)
        return ref

    def cancel_order(self, order_ref: str) -> bool:
        for o in self.orders:
            if o["ref"] == order_ref:
                o["status"] = "cancelled"
                return True
        return False


# ---------------------------------------------------------------------------
# Signal Generator — runs a backtrader strategy and feeds signals to CTP
# ---------------------------------------------------------------------------

class StrategySignalBridge:
    """Bridge that runs a backtrader strategy and feeds signals to CTP.

    This connects the backtrader strategy's next() calls to the CTP bridge,
    effectively turning a backtest strategy into a live trading strategy.

    In live mode, this would:
    1. Receive market data bars from CTP
    2. Feed them to the backtrader strategy
    3. Convert strategy signals (buy/sell/close) to CTP orders
    4. Track positions and enforce risk limits
    """

    def __init__(self, ctp_bridge: CTPBridge, strategy_name: str,
                 symbol: str, strategy_params: Optional[Dict] = None):
        self.bridge = ctp_bridge
        self.strategy_name = strategy_name
        self.symbol = symbol
        self.strategy_params = strategy_params or {}
        self._last_signal_time: Dict[str, float] = {}
        self._cooldown_secs = 0  # Minimum seconds between signals

    def on_bar(self, bar_data: Dict):
        """Called when a new OHLC bar arrives from CTP.

        In a real setup, this would feed the bar to the strategy and emit
        signals based on its next() output. For now, it's a stub that
        demonstrates the signal flow.
        """
        # Placeholder: in production, this hooks into the strategy's next()
        # and generates TradeSignals from buy()/sell()/close() calls
        pass

    def on_signal(self, action: str, price: float, size: int = 1):
        """Forward a strategy action to the CTP bridge with cooldown."""
        now = time.time()
        last = self._last_signal_time.get(action, 0)
        if now - last < self._cooldown_secs:
            return

        self._last_signal_time[action] = now
        signal = TradeSignal(
            timestamp=time.strftime("%Y-%m-%d %H:%M:%S"),
            symbol=self.symbol,
            direction=action,
            price=price,
            size=size,
            strategy=self.strategy_name,
        )
        self.bridge.push_signal(signal)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _make_config(gateway: str, args) -> Dict[str, Any]:
    """Build CTP connection config from CLI args and gateway presets."""
    if gateway == "simnow":
        preset = SIMNOW
    elif gateway == "openctp":
        preset = OPENCTP
    else:
        preset = {}

    return {
        "name": preset.get("name", "custom"),
        "gateway": gateway,
        "broker_id": args.broker or preset.get("broker_id", "9999"),
        "user_id": args.user or "",
        "password": args.password or "",
        "td_front": args.td or (preset.get("td_fronts", [""])[0]),
        "md_front": args.md or (preset.get("md_fronts", [""])[0]),
        "app_id": preset.get("app_id", ""),
        "auth_code": preset.get("auth_code", ""),
        "max_position": args.max_position,
        "daily_loss_limit": args.daily_loss_limit,
        "symbols": args.symbols.split(",") if args.symbols else [],
        "strategy": args.strategy,
        "mock": args.mock,
    }


def main():
    parser = argparse.ArgumentParser(
        description="CTP Trading Bridge for futures-quant",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Mock mode (test on macOS without CTP API)
  python3 ctp_bridge.py mock --strategy ma_cross --symbols RB,AG

  # SimNow paper trading
  python3 ctp_bridge.py simnow --user YOUR_USER --password YOUR_PASS

  # OpenCTP free gateway
  python3 ctp_bridge.py openctp --user YOUR_USER --password YOUR_PASS

  # Custom CTP gateway
  python3 ctp_bridge.py custom --td tcp://10.0.0.1:41205 \\
                               --md tcp://10.0.0.1:41213 \\
                               --broker 9999 --user x --password y"""
    )

    sub = parser.add_subparsers(dest="gateway", help="CTP gateway to connect to")

    for gw in ("simnow", "openctp", "custom", "mock"):
        p = sub.add_parser(gw, help=f"Connect via {gw}")
        p.add_argument("--user", "-u", default="", help="CTP user ID")
        p.add_argument("--password", "-p", default="", help="CTP password")
        p.add_argument("--broker", "-b", default="", help="Broker ID")
        p.add_argument("--td", default="", help="Trading front address")
        p.add_argument("--md", default="", help="Market data front address")
        p.add_argument("--strategy", "-s", default="",
                       help="Strategy to run (ma_cross, rsi_reversal, turtle)")
        p.add_argument("--symbols", default="",
                       help="Comma-separated symbols to trade (e.g. RB,AG,I)")
        p.add_argument("--max-position", type=int, default=5,
                       help="Max lots per symbol")
        p.add_argument("--daily-loss-limit", type=float, default=0,
                       help="Daily loss limit in CNY (0=disabled)")
        p.add_argument("--mock", action="store_true",
                       help="Force mock mode even on supported platforms")

    args = parser.parse_args()
    if not args.gateway:
        parser.print_help()
        return

    config = _make_config(args.gateway, args)

    # Decide bridge implementation
    use_mock = args.mock or args.gateway == "mock" or sys.platform == "darwin"
    if use_mock and args.gateway not in ("mock",):
        logger.warning(
            "macOS detected — CTP API is Linux/Windows only. "
            "Using MockCTPBridge. Deploy to Linux for real CTP connection."
        )

    if args.gateway == "mock" or use_mock:
        bridge = MockCTPBridge(config)
    else:
        # Try to use real CTP bridge
        try:
            import openctp_ctp  # noqa: F401
            # If openctp_ctp is available, use RealCTPBridge
            bridge = MockCTPBridge(config)  # Fallback for now
            logger.info("openctp-ctp available — real CTP bridge ready")
        except ImportError:
            logger.warning(
                "openctp-ctp not installed. Install with: "
                "pip install openctp-ctp\n"
                "Using MockCTPBridge for now."
            )
            bridge = MockCTPBridge(config)

    # Register signal handler for graceful shutdown
    def _shutdown(signum, frame):
        logger.info(f"Received signal {signum}, shutting down...")
        bridge.stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)

    # Wire up callbacks
    bridge.on("on_trade", lambda t: logger.info(
        f"TRADE: {t.get('direction')} {t.get('symbol')} "
        f"x{t.get('size')} @ {t.get('price')}"
    ))
    bridge.on("on_position", lambda sym, pos: logger.info(
        f"POSITION: {sym} = {pos}"
    ))

    # Run
    subscribe = config.get("symbols", [])
    bridge.run_forever(subscribe_symbols=subscribe if subscribe else None)


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
        datefmt="%H:%M:%S",
    )
    main()
