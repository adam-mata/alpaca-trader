"""
Alpaca Trading Bot - Three-Tick Confirmation Strategy
=====================================================
Strategy:
  1. DETECT: Watch ticks until direction_confirm_ticks consecutive ticks
             go the same way (all UP -> long, all DOWN -> short).
  2. OPEN:   Open a position in that direction.
  3. MONITOR:
       - Always:  if P&L >= +take_profit_usd  -> close, back to step 1
       - After wait_for_profit_ticks ticks have passed:
                  if P&L > 0 (any profit)     -> close, back to step 1
       - Until then: hold regardless of loss.

Config (config.json):
  symbol                - instrument to trade (e.g. "SPY")
  quantity              - shares per trade
  take_profit_usd       - immediate close when P&L reaches this
  wait_for_profit_ticks - after this many ticks, close on any profit > 0
  direction_confirm_ticks - consecutive same-direction ticks to open (default 3)
  paper_trading         - true = paper account, false = live (use with care!)

Stop commands (in console):
  q  + Enter  ->  stop & close position
  qq + Enter  ->  stop & leave position open (manage manually)
  r  + Enter  ->  reverse position (close current, open opposite)

Requirements:
  pip install alpaca-trade-api
"""

import os
import json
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

# ── Credentials (read from environment, never hardcode) ─────────────────────────
API_KEY    = os.environ.get("ALPACA_API_KEY", "")
API_SECRET = os.environ.get("ALPACA_API_SECRET", "")
# ──────────────────────────────────────────────────────────────────────────────


def load_config(path="config.json"):
    with open(path) as f:
        cfg = json.load(f)
    logger.info("Config loaded:")
    logger.info(f"  Symbol:               {cfg['symbol']}")
    logger.info(f"  Quantity:             {cfg['quantity']} share(s)")
    logger.info(f"  Take profit:          +${cfg['take_profit_usd']:.2f}")
    logger.info(f"  Wait-for-profit ticks: {cfg['wait_for_profit_ticks']}")
    logger.info(f"  Direction ticks:      {cfg['direction_confirm_ticks']} consecutive ticks to enter")
    logger.info(f"  Leave position below: -${cfg['leave_position_below']:.2f}")
    logger.info(f"  Abandoned pos TP:      +${cfg['wait_for_profit_usd']:.2f}")
    logger.info(f"  Mode:                 {'Paper' if cfg['paper_trading'] else 'LIVE'}")
    return cfg


def _watch_for_stop(stop_callback, stop_keep_callback, reverse_callback):
    """Daemon thread: q = stop & close | qq = stop & keep | r = reverse position."""
    print("\n  >> 'q' + Enter = stop & close  |  'qq' + Enter = stop & keep  |  'r' + Enter = reverse <<\n")
    while True:
        try:
            cmd = input().strip().lower()
            if cmd == 'qq':
                logger.warning("Stop command received -- shutting down, position LEFT OPEN.")
                stop_keep_callback()
                break
            elif cmd in ('q', 'quit', 'exit', 'stop'):
                logger.warning("Stop command received -- shutting down gracefully...")
                stop_callback()
                break
            elif cmd == 'r':
                logger.info("Manual reverse requested.")
                reverse_callback()
        except (EOFError, OSError):
            break


class AlpacaConnection:
    """Handles all Alpaca API calls."""

    def __init__(self, api_key, api_secret, paper=True):
        base = "https://paper-api.alpaca.markets" if paper else "https://api.alpaca.markets"
        self.api = tradeapi.REST(api_key, api_secret, base, api_version='v2')

    def connect(self):
        try:
            acc = self.api.get_account()
            logger.info(f"Connected to Alpaca | Status: {acc.status} | "
                        f"Buying power: ${float(acc.buying_power):,.2f}")
            return True
        except Exception as e:
            logger.error(f"Connection failed: {e}")
            return False

    def get_equity(self):
        """Return total account equity in USD, or None on failure."""
        try:
            return float(self.api.get_account().equity)
        except Exception:
            return None

    def is_market_open(self):
        try:
            return self.api.get_clock().is_open
        except Exception:
            return True

    def get_mid_price(self, symbol):
        """Return mid-price (bid+ask)/2, or None on failure."""
        try:
            q = self.api.get_latest_quote(symbol)
            bid, ask = float(q.bp), float(q.ap)
            if bid > 0 and ask > 0:
                return round((bid + ask) / 2, 4)
        except Exception as e:
            logger.error(f"Price fetch failed for {symbol}: {e}")
        return None

    def open_order(self, symbol, side, qty):
        """Submit a market order. side: 'buy' or 'sell'."""
        try:
            order = self.api.submit_order(
                symbol=symbol, qty=qty, side=side,
                type='market', time_in_force='day'
            )
            logger.info(f"Order submitted: {side.upper()} {qty} {symbol} | "
                        f"ID: {str(order.id)[:8]}...")
            return order.id
        except Exception as e:
            logger.error(f"Order failed ({side} {symbol}): {e}")
            return None

    def close_position(self, symbol):
        """Close entire position for symbol, retrying up to 4x."""
        self._cancel_open_orders(symbol)
        for attempt in range(4):
            try:
                self.api.close_position(symbol)
                logger.info(f"Position closed: {symbol}")
                return True
            except Exception as e:
                err = str(e).lower()
                if "position not found" in err or "no position" in err:
                    if attempt < 3:
                        logger.warning(f"Position not found for {symbol} -- "
                                       f"retrying in 2s... ({attempt + 1}/4)")
                        time.sleep(2)
                    else:
                        logger.warning(f"No position to close for {symbol} -- assuming flat.")
                        return True
                else:
                    logger.error(f"Close failed for {symbol}: {e}")
                    return False
        return False

    def set_take_profit(self, symbol, direction, qty, tp_price):
        """Place a GTC limit order to close an abandoned position at tp_price."""
        side = 'sell' if direction == 'long' else 'buy'
        try:
            order = self.api.submit_order(
                symbol=symbol, qty=qty, side=side,
                type='limit', limit_price=round(tp_price, 2),
                time_in_force='gtc'
            )
            logger.info(f"Take-profit set: {side.upper()} {qty} {symbol} "
                        f"@ ${tp_price:.2f} (GTC) | ID: {str(order.id)[:8]}...")
            return order.id
        except Exception as e:
            logger.error(f"Failed to set take-profit for {symbol}: {e}")
            return None

    def wait_for_flat(self, symbol, timeout=10):
        """Poll until the position in symbol is fully closed, up to timeout seconds."""
        for i in range(timeout):
            try:
                self.api.get_position(symbol)
                logger.info(f"Waiting for {symbol} to flatten... ({i+1}/{timeout}s)")
                time.sleep(1)
            except Exception as e:
                if "position does not exist" in str(e).lower() or "no position" in str(e).lower():
                    return True
                time.sleep(1)
        logger.warning(f"{symbol} may not have flattened within {timeout}s -- proceeding anyway.")
        return False

    def _cancel_open_orders(self, symbol):
        try:
            for order in self.api.list_orders(status='open', symbols=[symbol]):
                self.api.cancel_order(order.id)
                logger.info(f"Cancelled pending order {str(order.id)[:8]}... for {symbol}")
        except Exception as e:
            logger.warning(f"Could not cancel orders for {symbol}: {e}")


class Trader:
    """Single-position three-tick confirmation trader."""

    def __init__(self, alpaca, symbol, qty, take_profit,
                 wait_for_profit_ticks, confirm_ticks, leave_below, wait_for_profit_usd):
        self.alpaca                = alpaca
        self.symbol                = symbol
        self.qty                   = qty
        self.take_profit           = take_profit
        self.wait_for_profit_ticks = wait_for_profit_ticks
        self.confirm_ticks         = confirm_ticks
        self.leave_below           = leave_below
        self.wait_for_profit_usd   = wait_for_profit_usd

        self.position          = None   # {'direction', 'entry_price', 'qty'} or None
        self.running           = False
        self.keep_position     = False
        self.reverse_requested = False

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _pnl(self, price):
        if self.position['direction'] == 'long':
            return round((price - self.position['entry_price']) * self.position['qty'], 4)
        return round((self.position['entry_price'] - price) * self.position['qty'], 4)

    def _wait_for_price(self):
        while self.running:
            price = self.alpaca.get_mid_price(self.symbol)
            if price:
                return price
            time.sleep(1)
        return None

    # ── Phase 1: direction detection ──────────────────────────────────────────

    def _detect_direction(self):
        """
        Watch ticks until confirm_ticks consecutive ticks go the same way.
        Returns 'long', 'short', or None (stopped).
        """
        logger.info(f"Watching for {self.confirm_ticks} consecutive ticks in same direction...")
        prev = self._wait_for_price()
        if not prev:
            return None

        streak_dir   = None
        streak_count = 0

        while self.running:
            time.sleep(1)
            price = self._wait_for_price()
            if not price:
                return None

            if price > prev:    tick_dir = 'long'
            elif price < prev:  tick_dir = 'short'
            else:               tick_dir = None   # flat — resets streak

            if tick_dir and tick_dir == streak_dir:
                streak_count += 1
            elif tick_dir:
                streak_dir   = tick_dir
                streak_count = 1
            else:
                streak_dir   = None
                streak_count = 0

            arrow = 'UP' if tick_dir == 'long' else 'DOWN' if tick_dir == 'short' else 'FLAT'
            logger.info(f"Tick {arrow} (${price:.4f}) | "
                        f"Streak: {streak_count}/{self.confirm_ticks} {streak_dir or ''}")

            if streak_count >= self.confirm_ticks:
                logger.info(f"{streak_count} consecutive {arrow} ticks -> Opening {streak_dir.upper()}")
                return streak_dir

            prev = price
        return None

    # ── Phase 2: open ─────────────────────────────────────────────────────────

    def _open(self, direction):
        price = self._wait_for_price()
        if not price:
            return False
        side = 'buy' if direction == 'long' else 'sell'
        order_id = self.alpaca.open_order(self.symbol, side, self.qty)
        if order_id:
            self.position = {'direction': direction, 'entry_price': price, 'qty': self.qty}
            logger.info(f"Position opened: {direction.upper()} {self.symbol} @ ${price:.4f} | "
                        f"TP: +${self.take_profit:.2f} | "
                        f"Any-profit mode after {self.wait_for_profit_ticks} ticks")
            return True
        return False

    # ── Phase 3: close ────────────────────────────────────────────────────────

    def _close(self):
        if self.position is None:
            return
        self.alpaca.close_position(self.symbol)
        self.position = None

    # ── Main loop ─────────────────────────────────────────────────────────────

    def run(self):
        self.running = True
        try:
            if not self.alpaca.is_market_open():
                logger.warning("Market is currently closed. Waiting for open...")
                while not self.alpaca.is_market_open() and self.running:
                    time.sleep(30)
                if not self.running:
                    return
                logger.info("Market opened! Starting strategy.")

            while self.running:

                # ── PHASE 1: detect direction ─────────────────────────────
                direction = self._detect_direction()
                if not direction:
                    break

                # ── PHASE 2: open position ────────────────────────────────
                if not self._open(direction):
                    logger.error("Failed to open position -- retrying.")
                    time.sleep(2)
                    continue
                time.sleep(2)  # let order settle
                self.reverse_requested = False  # discard any 'r' typed during detection

                # ── PHASE 3: monitor position ─────────────────────────────
                ticks_held = 0

                while self.running and self.position is not None:
                    # Manual reverse check
                    if self.reverse_requested:
                        self.reverse_requested = False
                        old_dir = self.position['direction']
                        new_dir = 'short' if old_dir == 'long' else 'long'
                        logger.warning(f"MANUAL REVERSE: Closing {old_dir.upper()}, opening {new_dir.upper()}")
                        self._close()
                        self.alpaca.wait_for_flat(self.symbol)
                        if not self._open(new_dir):
                            logger.error("Manual reverse failed to open new position -- back to detection.")
                            break
                        ticks_held = 0
                        continue

                    if not self.alpaca.is_market_open():
                        logger.warning("Market closed mid-session -- closing position.")
                        self._close()
                        time.sleep(60)
                        break

                    price = self.alpaca.get_mid_price(self.symbol)
                    if not price:
                        time.sleep(1)
                        continue

                    ticks_held += 1
                    pnl        = self._pnl(price)
                    equity     = self.alpaca.get_equity()
                    equity_str = f"${equity:,.2f}" if equity is not None else "N/A"
                    in_patience = ticks_held < self.wait_for_profit_ticks
                    mode_str    = (f"HOLD ({ticks_held}/{self.wait_for_profit_ticks})"
                                   if in_patience else "ANY PROFIT")

                    logger.info(f"{self.symbol}: ${price:.4f} | "
                                f"Entry: ${self.position['entry_price']:.4f} | "
                                f"P&L: ${pnl:+.4f} | "
                                f"Portfolio: {equity_str} | "
                                f"Mode: {mode_str}")

                    if pnl >= self.take_profit:
                        logger.info(f"TAKE PROFIT: P&L ${pnl:+.4f} >= +${self.take_profit:.2f} -- closing.")
                        self._close()
                        time.sleep(1)

                    elif not in_patience and pnl > 0:
                        logger.info(f"ANY PROFIT: P&L ${pnl:+.4f} > 0 after {ticks_held} ticks -- closing.")
                        self._close()
                        time.sleep(1)

                    elif pnl <= -self.leave_below:
                        entry  = self.position['entry_price']
                        direc  = self.position['direction']
                        pp_share = self.wait_for_profit_usd / self.position['qty']
                        tp_price = (entry + pp_share) if direc == 'long' else (entry - pp_share)
                        logger.warning(f"ABANDON: P&L ${pnl:+.4f} <= -${self.leave_below:.2f} -- "
                                       f"leaving {direc.upper()} open, "
                                       f"setting TP @ ${tp_price:.2f} (+${self.wait_for_profit_usd:.2f})")
                        self.alpaca.set_take_profit(self.symbol, direc,
                                                    self.position['qty'], tp_price)
                        self.position = None

                    else:
                        time.sleep(1)

        except KeyboardInterrupt:
            logger.info("Interrupted by user.")
        except Exception as e:
            logger.error(f"Strategy error: {e}", exc_info=True)
        finally:
            self.running = False
            if self.position is not None:
                if self.keep_position:
                    logger.info(f"Position LEFT OPEN: {self.position['direction'].upper()} "
                                f"{self.symbol} @ ${self.position['entry_price']:.4f} "
                                f"qty {self.position['qty']}")
                else:
                    logger.info("Closing position before exit...")
                    self._close()
            logger.info("Alpaca connection released.")


if __name__ == "__main__":
    if not API_KEY or not API_SECRET:
        logger.error("Set ALPACA_API_KEY and ALPACA_API_SECRET environment variables first.")
        logger.error("Find them at: https://app.alpaca.markets -> Paper Trading -> API Keys")
        exit(1)

    cfg = load_config("config.json")

    alpaca = AlpacaConnection(API_KEY, API_SECRET, paper=cfg["paper_trading"])
    if not alpaca.connect():
        exit(1)

    trader = Trader(
        alpaca                = alpaca,
        symbol                = cfg["symbol"],
        qty                   = cfg["quantity"],
        take_profit           = cfg["take_profit_usd"],
        wait_for_profit_ticks = cfg["wait_for_profit_ticks"],
        confirm_ticks         = cfg["direction_confirm_ticks"],
        leave_below           = cfg["leave_position_below"],
        wait_for_profit_usd   = cfg["wait_for_profit_usd"],
    )

    def _sig(sig, frame):
        logger.warning("Ctrl+C received -- shutting down gracefully...")
        trader.running = False

    signal.signal(signal.SIGINT, _sig)
    signal.signal(signal.SIGTERM, _sig)

    def _stop_and_close():
        trader.running = False

    def _stop_and_keep():
        trader.keep_position = True
        trader.running = False

    def _request_reverse():
        trader.reverse_requested = True

    threading.Thread(
        target=_watch_for_stop,
        args=(_stop_and_close, _stop_and_keep, _request_reverse),
        daemon=True
    ).start()

    trader.run()
