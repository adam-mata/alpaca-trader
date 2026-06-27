"""
Alpaca Trading Bot - Grid Reversal Strategy (Single & Mirrored)
Paper Account Configuration

Strategy:
1. Observe first tick: if UP -> BUY main symbol, if DOWN -> BUY inverse symbol (or short)
2. Reversal at -1 spread (reverse position)
3. Take profit at +1.5 spread (finalize)
4. Next tick confirms next direction

PAIR MODE (recommended): Trade SPY (long S&P 500) + SH (short S&P 500 inverse ETF)
  - Tick UP   -> BUY SPY  (market rising)
  - Tick DOWN -> BUY SH   (market falling; SH rises ~1x when SPY drops)
  No short-selling restrictions apply.

MIRROR MODE: Run paired/opposite strategies on multiple symbols simultaneously

Symbols used:
  SPY  - SPDR S&P 500 ETF Trust
  SH   - ProShares Short S&P 500 (-1x inverse of SPY)
  UNG  - United States Natural Gas Fund ETF (tracks Natural Gas)

Requirements:
  pip install alpaca-trade-api
"""

import os
import time
import logging
import signal
import threading

try:
    import alpaca_trade_api as tradeapi
except ImportError:
    print("ERROR: alpaca-trade-api not installed.")
    print("Run: pip install alpaca-trade-api")
    exit(1)

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def _watch_for_stop(callback):
    """Daemon thread: type 'q' + Enter to stop trading and close all positions."""
    print("\n  >> Type 'q' + Enter at any time to stop trading gracefully. <<\n")
    while True:
        try:
            if input().strip().lower() in ('q', 'quit', 'exit', 'stop'):
                logger.warning("Stop command received -- shutting down gracefully...")
                callback()
                break
        except (EOFError, OSError):
            break


class AlpacaConnection:
    """Alpaca Trading API Connection Handler"""

    def __init__(self, api_key, api_secret, paper=True):
        self.api_key = api_key
        self.api_secret = api_secret
        self.paper = paper
        self.base_url = "https://paper-api.alpaca.markets" if paper else "https://api.alpaca.markets"
        self.api = None

    def connect(self):
        try:
            self.api = tradeapi.REST(self.api_key, self.api_secret, self.base_url, api_version='v2')
            account = self.api.get_account()
            logger.info(f"Connected to Alpaca ({'Paper' if self.paper else 'Live'} Trading)")
            logger.info(f"Account status: {account.status} | Buying power: ${float(account.buying_power):,.2f}")
            return True
        except Exception as e:
            logger.error(f"Connection failed: {e}")
            return False

    def get_symbol_info(self, symbol):
        try:
            quote = self.api.get_latest_quote(symbol)
            bid = float(quote.bp)
            ask = float(quote.ap)
            spread = round(ask - bid, 4)
            if spread <= 0:
                spread = 0.01
            return {"spreadRaw": spread, "volumeMin": 1}
        except Exception as e:
            logger.error(f"Failed to get symbol info for {symbol}: {e}")
            return None

    def get_current_price(self, symbol):
        try:
            quote = self.api.get_latest_quote(symbol)
            return {"bid": float(quote.bp), "ask": float(quote.ap), "timestamp": str(quote.t)}
        except Exception as e:
            logger.error(f"Price fetch failed for {symbol}: {e}")
            return {"bid": None, "ask": None, "timestamp": None}

    def open_trade(self, symbol, cmd_type, qty):
        """cmd_type: 0=BUY, 1=SELL (short)"""
        side = 'buy' if cmd_type == 0 else 'sell'
        try:
            order = self.api.submit_order(symbol=symbol, qty=qty, side=side,
                                          type='market', time_in_force='day')
            logger.info(f"Order submitted: {side.upper()} {qty} {symbol} | ID: {str(order.id)[:8]}...")
            return {"order": order.id}
        except Exception as e:
            logger.error(f"Order failed for {symbol}: {e}")
            return None

    def cancel_open_orders(self, symbol):
        """Cancel any pending orders for symbol (so we can close the position cleanly)."""
        try:
            orders = self.api.list_orders(status='open', symbols=[symbol])
            for order in orders:
                self.api.cancel_order(order.id)
                logger.info(f"Cancelled pending order {str(order.id)[:8]}... for {symbol}")
        except Exception as e:
            logger.warning(f"Could not cancel orders for {symbol}: {e}")

    def close_trade(self, symbol):
        """Close position for symbol, retrying if the order hasn't filled yet."""
        self.cancel_open_orders(symbol)
        for attempt in range(4):
            try:
                self.api.close_position(symbol)
                logger.info(f"Position closed for {symbol}")
                return True
            except Exception as e:
                err = str(e).lower()
                if "position not found" in err or "no position" in err:
                    if attempt < 3:
                        logger.warning(f"Position not found for {symbol} (order may still be filling) "
                                       f"-- retrying in 2s... (attempt {attempt + 1}/4)")
                        time.sleep(2)
                    else:
                        logger.warning(f"No position to close for {symbol} after 4 attempts -- assuming order was cancelled.")
                        return True  # nothing to close, treat as success
                else:
                    logger.error(f"Close failed for {symbol}: {e}")
                    return False
        return False

    def is_market_open(self):
        try:
            clock = self.api.get_clock()
            return clock.is_open
        except Exception:
            return True

    def is_shortable(self, symbol):
        try:
            asset = self.api.get_asset(symbol)
            return asset.shortable and asset.easy_to_borrow
        except Exception:
            return False

    def disconnect(self):
        logger.info("Alpaca connection released")


class GridTrader:
    """Alpaca ETF Grid Trading Strategy with optional inverse-ETF pair support."""

    def __init__(self, api_key, api_secret, symbol="USO", inverse_symbol=None,
                 paper=True, trader_id=0, take_profit_multiplier=1.5):
        """
        Args:
            symbol:           Main trading symbol (e.g. "USO")
            inverse_symbol:   Inverse ETF for bearish positions (e.g. "SCO").
                              When set, buying SCO replaces shorting USO entirely.
            take_profit_multiplier: TP at +N * spread (default 1.5; try 2.0)
                                    NOTE: only used when FIXED_BOUNDARIES = False
        """
        self.alpaca = AlpacaConnection(api_key, api_secret, paper)
        self.symbol = symbol
        self.inverse_symbol = inverse_symbol
        self.trader_id = trader_id
        self.take_profit_multiplier = take_profit_multiplier

        # ------------------------------------------------------------------
        # BOUNDARIES (active)
        # Per-symbol fixed dollar thresholds: {symbol: (reversal, take_profit)}
        # Set FIXED_BOUNDARIES = False to revert to spread-based thresholds below.
        # ------------------------------------------------------------------
        self.FIXED_BOUNDARIES = True
        self.SYMBOL_BOUNDARIES = {
            "SPY": (-1.00,  2.00),   # reversal at -$1.00 | take profit at +$2.00
            "SH":  (-0.05,  0.05),   # reversal at -$0.05 | take profit at +$0.05
        }

        self.entry_price = None
        self.spread_value = None
        self.inverse_spread_value = None
        self.current_order = None
        self.order_direction = None   # 0=bullish, 1=bearish
        self.position_state = "IDLE"  # IDLE, LONG, SHORT
        self.active_symbol = None     # symbol currently held
        self.qty = None
        self.inverse_qty = None
        self.can_short = False
        self.running = False
        self.lock = threading.Lock()

    def initialize(self):
        if not self.alpaca.connect():
            return False

        info = self.alpaca.get_symbol_info(self.symbol)
        if not info:
            logger.error(f"[Trader {self.trader_id}] Failed to get info for {self.symbol}")
            return False

        self.spread_value = info.get("spreadRaw", 0.01)
        self.qty = info.get("volumeMin", 1)
        logger.info(f"[Trader {self.trader_id}] Symbol:               {self.symbol}")
        logger.info(f"[Trader {self.trader_id}] Spread:               ${self.spread_value:.4f}")
        logger.info(f"[Trader {self.trader_id}] Shares per trade:     {self.qty}")

        if self.inverse_symbol:
            inv_info = self.alpaca.get_symbol_info(self.inverse_symbol)
            if not inv_info:
                logger.error(f"[Trader {self.trader_id}] Failed to get info for {self.inverse_symbol}")
                return False
            self.inverse_spread_value = inv_info.get("spreadRaw", 0.01)
            self.inverse_qty = inv_info.get("volumeMin", 1)
            logger.info(f"[Trader {self.trader_id}] Inverse symbol:       {self.inverse_symbol} "
                        f"(spread ${self.inverse_spread_value:.4f}, qty {self.inverse_qty})")
            logger.info(f"[Trader {self.trader_id}] Mode:                 PAIR "
                        f"(UP -> {self.symbol} / DOWN -> {self.inverse_symbol})")
        else:
            self.can_short = self.alpaca.is_shortable(self.symbol)
            logger.info(f"[Trader {self.trader_id}] Short selling:        "
                        f"{'Allowed' if self.can_short else 'Not allowed (BUY-only mode)'}")

        if self.FIXED_BOUNDARIES:
            for sym, (rev, tp) in self.SYMBOL_BOUNDARIES.items():
                logger.info(f"[Trader {self.trader_id}] Boundaries [{sym}]:      "
                            f"Reversal: ${rev:.2f} | Take Profit: +${tp:.2f}")
        else:
            logger.info(f"[Trader {self.trader_id}] Boundaries:           SPREAD-BASED "
                        f"(TP Multiplier: {self.take_profit_multiplier}x | "
                        f"TP at +${self.take_profit_multiplier * self.spread_value:.4f})")
        return True

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _active_spread(self):
        """Spread for the symbol we currently hold."""
        if self.active_symbol == self.inverse_symbol and self.inverse_spread_value:
            return self.inverse_spread_value
        return self.spread_value

    def _bearish_label(self):
        return f"BUY {self.inverse_symbol} (inverse ETF)" if self.inverse_symbol else "SELL short"

    def _get_ref_price(self):
        """Get mid-price of the main symbol (USO) for direction detection."""
        tick = self.alpaca.get_current_price(self.symbol)
        while not tick["bid"]:
            time.sleep(1)
            tick = self.alpaca.get_current_price(self.symbol)
        return (tick["bid"] + tick["ask"]) / 2

    # ------------------------------------------------------------------
    # Position management
    # ------------------------------------------------------------------

    def open_position(self, direction):
        """
        direction 0 = bullish -> buy main symbol
        direction 1 = bearish -> buy inverse ETF (or short main if no inverse)
        """
        if direction == 0:
            trade_symbol, trade_qty, trade_cmd = self.symbol, self.qty, 0
        elif self.inverse_symbol:
            trade_symbol, trade_qty, trade_cmd = self.inverse_symbol, self.inverse_qty, 0
        elif self.can_short:
            trade_symbol, trade_qty, trade_cmd = self.symbol, self.qty, 1
        else:
            logger.warning(f"[Trader {self.trader_id}] Bearish signal but no inverse/short available -> BUY instead")
            trade_symbol, trade_qty, trade_cmd, direction = self.symbol, self.qty, 0, 0

        tick = self.alpaca.get_current_price(trade_symbol)
        if not tick["bid"]:
            logger.error(f"[Trader {self.trader_id}] Price unavailable for {trade_symbol}")
            return False

        self.entry_price = (tick["bid"] + tick["ask"]) / 2
        order = self.alpaca.open_trade(symbol=trade_symbol, cmd_type=trade_cmd, qty=trade_qty)

        if order:
            self.current_order = order.get("order")
            self.order_direction = direction
            self.active_symbol = trade_symbol
            self.position_state = "LONG" if direction == 0 else "SHORT"
            label = f"LONG {trade_symbol}" if direction == 0 else f"SHORT via {trade_symbol}"
            logger.info(f"[Trader {self.trader_id}] Position opened: {label} @ ${self.entry_price:.4f}")
            return True

        self.entry_price = None
        self.active_symbol = None
        return False

    def close_position(self):
        if self.position_state == "IDLE" or not self.active_symbol:
            return False
        success = self.alpaca.close_trade(self.active_symbol)
        if success:
            self.position_state = "IDLE"
            self.current_order = None
            self.active_symbol = None
            self.entry_price = None
            logger.info(f"[Trader {self.trader_id}] Position closed")
            return True
        return False

    def reverse_position(self):
        if self.position_state == "IDLE":
            return False
        logger.info(f"[Trader {self.trader_id}] Reversing position ({self.position_state} -> opposite)...")
        self.alpaca.close_trade(self.active_symbol)
        self.active_symbol = None
        time.sleep(1)
        self.open_position(direction=1 if self.order_direction == 0 else 0)

    # ------------------------------------------------------------------
    # Main strategy loop
    # ------------------------------------------------------------------

    def execute_strategy(self):
        logger.info(f"[Trader {self.trader_id}] === Starting Grid Trading Strategy for {self.symbol} ===")
        self.running = True

        try:
            # Wait for market to open
            if not self.alpaca.is_market_open():
                logger.warning(f"[Trader {self.trader_id}] Market is currently closed. Waiting for open...")
                while not self.alpaca.is_market_open() and self.running:
                    time.sleep(30)
                if not self.running:
                    logger.info(f"[Trader {self.trader_id}] Stop requested while waiting for market -- exiting.")
                    return
                logger.info(f"[Trader {self.trader_id}] Market opened! Starting strategy.")

            # STEP 1: determine initial direction from first tick
            logger.info(f"[Trader {self.trader_id}] STEP 1: Observing first tick to determine direction...")
            snapshot = self._get_ref_price()
            logger.info(f"[Trader {self.trader_id}] Snapshot: ${snapshot:.4f} | Waiting for next tick...")
            time.sleep(1)
            next_price = self._get_ref_price()

            if next_price > snapshot:
                logger.info(f"[Trader {self.trader_id}] First tick UP (${next_price:.4f} > ${snapshot:.4f}) -> Opening BUY {self.symbol}")
                self.open_position(direction=0)
            elif next_price < snapshot:
                logger.info(f"[Trader {self.trader_id}] First tick DOWN (${next_price:.4f} < ${snapshot:.4f}) -> Opening {self._bearish_label()}")
                self.open_position(direction=1)
            else:
                logger.info(f"[Trader {self.trader_id}] First tick FLAT -> waiting one more tick...")
                time.sleep(1)
                extra = self._get_ref_price()
                if extra >= next_price:
                    logger.info(f"[Trader {self.trader_id}] Extra tick UP/FLAT -> Opening BUY {self.symbol}")
                    self.open_position(direction=0)
                else:
                    logger.info(f"[Trader {self.trader_id}] Extra tick DOWN -> Opening {self._bearish_label()}")
                    self.open_position(direction=1)
            time.sleep(2)

            # MAIN LOOP
            while self.running:
                if not self.alpaca.is_market_open():
                    logger.warning(f"[Trader {self.trader_id}] Market closed - pausing trading...")
                    if self.position_state != "IDLE":
                        self.close_position()
                    time.sleep(60)
                    continue

                if self.entry_price is None or self.position_state == "IDLE" or not self.active_symbol:
                    time.sleep(1)
                    continue

                tick = self.alpaca.get_current_price(self.active_symbol)
                if not tick["bid"]:
                    time.sleep(1)
                    continue

                current_price = (tick["bid"] + tick["ask"]) / 2
                price_change = round(current_price - self.entry_price, 4)
                # active_spread = self._active_spread()  # spread-based boundaries (disabled)

                # Determine thresholds
                if self.FIXED_BOUNDARIES:
                    # Per-symbol fixed boundaries; fall back to USO values if symbol not listed
                    _rev, _tp = self.SYMBOL_BOUNDARIES.get(
                        self.active_symbol,
                        self.SYMBOL_BOUNDARIES.get("USO", (-1.00, 2.00))
                    )
                    reversal_trigger    = _rev
                    take_profit_trigger = _tp
                else:
                    # Spread-based boundaries (original logic)
                    active_spread       = self._active_spread()
                    reversal_trigger    = -active_spread
                    take_profit_trigger =  self.take_profit_multiplier * active_spread

                logger.info(
                    f"[Trader {self.trader_id}] {self.active_symbol}: ${current_price:.4f} | "
                    f"Entry: ${self.entry_price:.4f} | Change: ${price_change:+.4f} | "
                    f"State: {self.position_state} | "
                    f"Bounds: [{reversal_trigger:+.2f}, +{take_profit_trigger:.2f}]"
                )

                # CONDITION 1: REVERSAL
                # if price_change < -active_spread:  # spread-based (disabled)
                if price_change <= reversal_trigger:
                    logger.warning(
                        f"[Trader {self.trader_id}] CONDITION 1 - REVERSAL: "
                        f"dropped ${abs(price_change):.4f} (trigger >=${abs(reversal_trigger):.2f})"
                    )
                    self.reverse_position()
                    time.sleep(2)
                    continue

                # CONDITION 2: TAKE PROFIT
                # elif price_change > self.take_profit_multiplier * active_spread:  # spread-based (disabled)
                elif price_change >= take_profit_trigger:
                    logger.info(
                        f"[Trader {self.trader_id}] CONDITION 2 - TAKE PROFIT: "
                        f"rose ${price_change:.4f} (trigger >${take_profit_trigger:.2f})"
                    )
                    self.close_position()

                    # Re-observe main symbol for next direction
                    logger.info(f"[Trader {self.trader_id}] Waiting for tick to determine next direction...")
                    time.sleep(2)
                    ref = self._get_ref_price()
                    time.sleep(1)
                    nxt = self._get_ref_price()

                    if nxt < ref:
                        logger.info(f"[Trader {self.trader_id}] Tick DOWN -> Opening {self._bearish_label()}")
                        self.open_position(direction=1)
                    else:
                        logger.info(f"[Trader {self.trader_id}] Tick UP -> Opening BUY {self.symbol}")
                        self.open_position(direction=0)
                    time.sleep(2)

                # CONDITION 3: HOLD
                else:
                    logger.debug(
                        f"[Trader {self.trader_id}] CONDITION 3 - HOLD: "
                        f"in range (${reversal_trigger:+.2f} to +${take_profit_trigger:.2f})"
                    )

                time.sleep(1)

        except KeyboardInterrupt:
            logger.info(f"[Trader {self.trader_id}] Interrupted by user")
        except Exception as e:
            logger.error(f"[Trader {self.trader_id}] Strategy error: {e}")
        finally:
            self.running = False
            if self.position_state != "IDLE":
                logger.info(f"[Trader {self.trader_id}] Closing open position before exit...")
                self.close_position()
            self.alpaca.disconnect()

    def run(self):
        self.execute_strategy()


class MirroredTrader:
    """Multi-Symbol Mirrored Trading Strategy"""

    def __init__(self, api_key, api_secret, symbols=None, mirror_mode="independent",
                 paper=True, take_profit_multiplier=1.5):
        self.api_key = api_key
        self.api_secret = api_secret
        self.symbols = symbols or ["USO", "UNG"]
        self.mirror_mode = mirror_mode
        self.paper = paper
        self.take_profit_multiplier = take_profit_multiplier
        self.traders = {}
        self.threads = []
        self.running = False
        self.state_lock = threading.Lock()
        logger.info(f"MirroredTrader: {len(self.symbols)} symbols, mode={mirror_mode}, TP={take_profit_multiplier}x")

    def initialize_all(self):
        for idx, symbol in enumerate(self.symbols):
            trader = GridTrader(
                self.api_key, self.api_secret, symbol=symbol,
                paper=self.paper, trader_id=idx,
                take_profit_multiplier=self.take_profit_multiplier
            )
            if trader.initialize():
                self.traders[symbol] = trader
                logger.info(f"OK {symbol} trader initialized")
            else:
                logger.error(f"FAIL {symbol} trader failed to initialize")
                return False
        return len(self.traders) == len(self.symbols)

    def run_all(self):
        self.running = True
        logger.info(f"=== Starting {len(self.traders)} traders in MIRROR MODE: {self.mirror_mode} ===")

        def _sig(sig, frame):
            logger.warning("Ctrl+C received -- shutting down gracefully...")
            self.stop_all()

        signal.signal(signal.SIGINT, _sig)
        signal.signal(signal.SIGTERM, _sig)
        threading.Thread(target=_watch_for_stop, args=(self.stop_all,), daemon=True).start()

        try:
            for symbol, trader in self.traders.items():
                t = threading.Thread(target=trader.run, name=f"Trader-{symbol}", daemon=False)
                t.start()
                self.threads.append(t)
                logger.info(f"[{self.mirror_mode.upper()}] Thread started for {symbol}")

            while any(t.is_alive() for t in self.threads):
                for t in self.threads:
                    t.join(timeout=0.5)
        except Exception as e:
            logger.error(f"Mirrored trader error: {e}")
            self.stop_all()

    def stop_all(self):
        self.running = False
        for symbol, trader in self.traders.items():
            trader.running = False
            if trader.position_state != "IDLE":
                logger.info(f"Closing {symbol} position...")
                trader.close_position()
        for t in self.threads:
            t.join(timeout=5)
        logger.info("All traders stopped")

    def get_summary(self):
        summary = {}
        with self.state_lock:
            for symbol, trader in self.traders.items():
                summary[symbol] = {
                    "state": trader.position_state,
                    "active_symbol": trader.active_symbol,
                    "entry_price": trader.entry_price,
                    "order": trader.current_order,
                    "qty": trader.qty
                }
        return summary

    def get_condition_status(self):
        status = {}
        with self.state_lock:
            for symbol, trader in self.traders.items():
                if trader.position_state == "IDLE":
                    status[symbol] = {"condition": "WAITING_ENTRY"}
                elif trader.entry_price and trader.current_order and trader.active_symbol:
                    tick = trader.alpaca.get_current_price(trader.active_symbol)
                    if tick["bid"]:
                        current_price = (tick["bid"] + tick["ask"]) / 2
                        price_change = current_price - trader.entry_price
                        spread = trader._active_spread()
                        if price_change < -spread:
                            cond = "1_REVERSAL_TRIGGERED"
                        elif price_change > trader.take_profit_multiplier * spread:
                            cond = "2_TAKE_PROFIT_TRIGGERED"
                        else:
                            cond = "3_HOLDING"
                        status[symbol] = {
                            "condition": cond,
                            "active_symbol": trader.active_symbol,
                            "current_price": current_price,
                            "entry_price": trader.entry_price,
                            "price_change": price_change,
                            "position": trader.position_state
                        }
                    else:
                        status[symbol] = {"condition": "ERROR", "error": "Cannot fetch price"}
                else:
                    status[symbol] = {"condition": "IDLE"}
        return status


if __name__ == "__main__":
    API_KEY = os.environ.get("ALPACA_API_KEY", "")
    API_SECRET = os.environ.get("ALPACA_API_SECRET", "")
    PAPER = True

    if not API_KEY or not API_SECRET:
        logger.error("Set ALPACA_API_KEY and ALPACA_API_SECRET environment variables first.")
        logger.error("Find them at: https://app.alpaca.markets -> Paper Trading -> API Keys")
        exit(1)

    # =========================================================================
    # OPTION 1: PAIR TRADING -- SPY (long S&P 500) + SH (short S&P 500 inverse ETF)
    #   Tick UP   -> BUY SPY  (market rising)
    #   Tick DOWN -> BUY SH   (market falling; SH rises ~1x when SPY drops)
    #   No short-selling restrictions apply.
    # =========================================================================
    if True:
        logger.info("=" * 60)
        logger.info("MODE: PAIR TRADING (SPY + SH)")
        logger.info("  Bullish market -> BUY SPY")
        logger.info("  Bearish market -> BUY SH (inverse ETF, no shorting needed)")
        logger.info("=" * 60)

        trader = GridTrader(
            API_KEY, API_SECRET,
            symbol="SPY",
            inverse_symbol="SH",
            paper=PAPER,
            take_profit_multiplier=2.0
        )

        if trader.initialize():
            def _sig(sig, frame):
                logger.warning("Ctrl+C received -- shutting down gracefully...")
                trader.running = False

            signal.signal(signal.SIGINT, _sig)
            signal.signal(signal.SIGTERM, _sig)
            threading.Thread(
                target=_watch_for_stop,
                args=(lambda: setattr(trader, 'running', False),),
                daemon=True
            ).start()
            trader.execute_strategy()
        else:
            logger.error("Failed to initialize trader")

    # =========================================================================
    # OPTION 2: MIRRORED TRADING - INDEPENDENT MODE
    # =========================================================================
    if False:
        mirrored = MirroredTrader(
            api_key=API_KEY, api_secret=API_SECRET,
            symbols=["USO", "UNG"], mirror_mode="independent",
            paper=PAPER, take_profit_multiplier=2.0
        )
        if mirrored.initialize_all():
            mirrored.run_all()
        else:
            logger.error("Failed to initialize mirrored traders")

    # =========================================================================
    # OPTION 3: MIRRORED TRADING - OPPOSITE MODE (HEDGING)
    # =========================================================================
    if False:
        mirrored = MirroredTrader(
            api_key=API_KEY, api_secret=API_SECRET,
            symbols=["USO", "UNG"], mirror_mode="opposite",
            paper=PAPER, take_profit_multiplier=2.0
        )
        if mirrored.initialize_all():
            mirrored.run_all()
        else:
            logger.error("Failed to initialize mirrored traders")

    # =========================================================================
    # OPTION 4: MIRRORED TRADING - SYNC MODE
    # =========================================================================
    if False:
        mirrored = MirroredTrader(
            api_key=API_KEY, api_secret=API_SECRET,
            symbols=["USO", "UNG"], mirror_mode="sync",
            paper=PAPER, take_profit_multiplier=2.0
        )
        if mirrored.initialize_all():
            mirrored.run_all()
        else:
            logger.error("Failed to initialize mirrored traders")
