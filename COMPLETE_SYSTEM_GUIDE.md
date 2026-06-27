# Complete Alpaca Trading Bot System Guide

A comprehensive guide to the Grid Reversal Strategy with Mirroring capabilities for the Alpaca Trading platform.

---

## Table of Contents

1. [Overview](#overview)
2. [The Strategy](#the-strategy)
3. [Three Conditions Explained](#three-conditions-explained)
4. [Trading Modes](#trading-modes)
5. [How to Set Up](#how-to-set-up)
6. [Parameters & Configuration](#parameters--configuration)
7. [Real-World Examples](#real-world-examples)
8. [Expected Performance](#expected-performance)
9. [Best Practices](#best-practices)
10. [Troubleshooting](#troubleshooting)

---

## Overview

### What Is This System?

A fully automated **grid-based reversal trading bot** for Alpaca paper/live accounts that:
- Trades energy ETFs like USO (WTI Oil) and UNG (Natural Gas)
- Uses a three-condition decision system for every price check
- Supports multiple trading symbols simultaneously
- Can mirror positions (hedging, sync, or independent)
- Manages trades automatically with no manual intervention

### Key Features

✅ **Automated Trading** - Runs during market hours once started  
✅ **Three Conditions** - Clear, deterministic logic every second  
✅ **Multi-Symbol** - Trade multiple ETFs in parallel  
✅ **Mirroring** - Hedging, sync, or independent modes  
✅ **Configurable** - Easy parameter adjustment via config.py  
✅ **Detailed Logging** - See every trade and decision  
✅ **Thread-Safe** - Parallel execution with safety locks  
✅ **Paper & Live** - Test safely before real money  

### Symbols Used

| Symbol | Asset | Tracks |
|--------|-------|--------|
| USO | United States Oil Fund ETF | WTI Crude Oil |
| UNG | United States Natural Gas Fund ETF | Natural Gas |
| GLD | SPDR Gold Shares ETF | Gold |
| SLV | iShares Silver Trust ETF | Silver |

### System Architecture

```
┌──────────────────────────────────────────────────┐
│        ALPACA TRADING BOT (Main Process)         │
└──────────────────────────────────────────────────┘
                        ↓
        ┌───────────────┬───────────────┐
        ↓               ↓               ↓
    ┌────────┐  ┌──────────────┐  ┌───────────┐
    │ Single │  │ Independent  │  │ Opposite/ │
    │ Symbol │  │  Mirror      │  │ Sync      │
    └────────┘  └──────────────┘  └───────────┘
        ↓       (Thread 1,2...)         ↓
    1 Trader    Multiple Traders    Multiple Traders
    (1 thread)   (1 thread each)     (1 thread each)
        ↓               ↓                 ↓
    execute_      execute_strategy  execute_strategy
    strategy()    for each symbol   for each symbol
        ↓               ↓                 ↓
    Loop: Check   Loop: Check       Loop: Check
    price every   price every       price every
    1 second      1 second          1 second
```

---

## The Strategy

### Core Concept: Grid Trading with Reversals

**Grid trading** profits from price oscillations. Instead of predicting direction, the bot reverses positions when price moves against you, and takes profit when price moves in your favour.

### How It Works (Step by Step)

```
START
  ↓
1. ENTRY: Observe first tick — if price goes UP → BUY, if DOWN → SELL
  ↓
2. MONITORING LOOP (every 1 second):
   ├─ Check current price
   ├─ Calculate price change from entry
   ├─ Apply ONE of three conditions:
   │  ├─ CONDITION 1: Price drops by 1 spread → REVERSE
   │  ├─ CONDITION 2: Price rises by 1.5-3.0 spread → TAKE PROFIT
   │  └─ CONDITION 3: Price between bounds → HOLD (wait)
   │
3. IF CONDITION 1 (REVERSAL):
   ├─ Close the current position
   ├─ Open the opposite position
   └─ Reset entry, continue loop
   ↓
4. IF CONDITION 2 (TAKE PROFIT):
   ├─ Close the current position
   ├─ Profit locked!
   ├─ Wait for next tick signal
   ├─ Decide next direction based on tick
   └─ Open new position
   ↓
5. IF CONDITION 3 (HOLD):
   ├─ Do nothing
   ├─ Wait 1 second
   └─ Check price again
   ↓
6. REPEAT from step 2
```

### Why This Works

1. **Profits from volatility** - Doesn't need big trends, just oscillations
2. **Controlled risk** - Reversal at -1 spread caps loss per cycle
3. **Frequent entries** - Multiple trades during market hours
4. **Low stress** - Mechanical rules, no emotion
5. **Scalable** - Works with 1 share or 100 shares

### Example: USO (WTI Oil ETF) Trading

```
Spread value: $0.01 (typical for USO)

10:00:00 - SNAPSHOT: $75.00 | Waiting for first tick...
10:00:01 - First tick: $75.003 (UP) → Opening BUY
           Entry: BUY @ $75.003

10:00:05 - Price: $75.008 | Change: +$0.005
           CONDITION 3 (HOLD) → Continue monitoring

10:00:10 - Price: $74.991 | Change: -$0.012
           ⚡ CONDITION 1 TRIGGERED (drops > 1 spread of $0.01)
           REVERSE: Close BUY @ $74.991, Open SELL @ $74.991

10:00:15 - New entry: SELL @ $74.991

10:00:30 - Price: $74.971 | Change: -$0.020
           🎯 CONDITION 2 TRIGGERED (rises > 2.0 spread = $0.02)
           TAKE PROFIT: Close SELL @ $74.971
           Profit: $74.991 - $74.971 = +$0.02/share

10:00:35 - Wait for next tick...
           Price $74.967 (DOWN from TP price)
           Decision: Open SELL @ $74.967
```

---

## Three Conditions Explained

The bot checks one of three conditions **every single second**. Exactly ONE condition will be true at any time.

### Condition 1: REVERSAL (⚡)

**When:** Price drops by **1 × spread value**  
**Action:** Reverse the position (flip direction)  
**Purpose:** Limit losses, start fresh in opposite direction  
**Log Level:** WARNING

```python
IF price_change < -1 × spread_value:
    CLOSE current position
    OPEN opposite position
    RESET entry price
    CONTINUE monitoring
```

### Condition 2: TAKE PROFIT (🎯)

**When:** Price rises by **X × spread value** (configurable: 1.5, 2.0, 2.5...)  
**Action:** Close position and start new cycle  
**Purpose:** Lock in profits early  
**Log Level:** INFO

```python
ELIF price_change > X × spread_value:
    CLOSE current position (profit locked)
    WAIT for next tick signal
    IF next price DOWN: OPEN SELL
    IF next price UP: OPEN BUY
    CONTINUE monitoring
```

### Condition 3: HOLD (⏸️)

**When:** Price is between Condition 1 and Condition 2 triggers  
**Action:** Do nothing, just wait  
**Purpose:** Patient monitoring  
**Log Level:** DEBUG (not shown by default)

**99% of the time you're in Condition 3, just waiting for the market to move!**

---

## Trading Modes

### Mode 1: SINGLE SYMBOL

Trade **one ETF only** (e.g. USO).

**Use Case:** Learning the strategy, testing on one instrument, low complexity.

**Pros:** Simple to understand, easy to debug, focused risk management.  
**Cons:** Only one income source, not diversified.

---

### Mode 2: INDEPENDENT MIRROR

Trade **multiple ETFs independently** — each symbol trades its own grid.

**Key Point:** Each symbol makes decisions independently. USO can be in CONDITION 3 while UNG is in CONDITION 2.

**Use Case:** Diversify income across energy instruments.

**Pros:** Multiple income sources, diversified, reduced single-instrument risk.  
**Cons:** More complex setup, multiple spreads to pay.

---

### Mode 3: OPPOSITE MIRROR (HEDGING) ⭐

When **one symbol is LONG, the other is SHORT** — hedging strategy.

**Why This Works:** USO and UNG are correlated (~0.6-0.7). When correlation holds, small offsetting gains/losses. When correlation breaks, one leg makes outsized profit.

```
Scenario 1: Correlation Holds (70% of time)
├─ USO +$0.02 (TP hit)
├─ UNG -$0.01 (reversed)
└─ Net: +$0.01 (small win — insurance cost)

Scenario 2: Correlation Breaks (30% of time)
├─ USO +$0.05 (big move)
├─ UNG +$0.04 (also profits — both reversed!)
└─ Net: +$0.09 (major win!)
```

**Use Case:** Advanced risk management, statistical arbitrage, experienced traders.

---

### Mode 4: SYNC MIRROR

Both symbols **always move in the same direction** simultaneously.

**Use Case:** Amplify directional bias when you're bullish or bearish on energy.

**Pros:** Amplified profits in trending markets.  
**Cons:** 2x risk, loses both legs if direction is wrong.

---

## How to Set Up

### Step 1: Create Alpaca Paper Account

1. Go to [https://app.alpaca.markets](https://app.alpaca.markets)
2. Sign up / log in
3. Switch to **"Paper Trading"** mode (top-right toggle)
4. Go to **Overview → Your API Keys → Regenerate**
5. Copy your **API Key ID** and **Secret Key**

### Step 2: Install the Alpaca Library

```bash
pip install alpaca-trade-api
```

### Step 3: Add Your Credentials (Environment Variables)

The bot reads your Alpaca credentials from two environment variables — **never** hardcode
them in the source, especially since this repo is public. Anything committed to git is
permanently recoverable from history.

| Variable | Value |
|----------|-------|
| `ALPACA_API_KEY` | your **API Key ID** |
| `ALPACA_API_SECRET` | your **Secret Key** |

**Windows (PowerShell):**
```powershell
# Current session only
$env:ALPACA_API_KEY    = "your-key-id"
$env:ALPACA_API_SECRET = "your-secret-key"

# Persist across sessions (re-open the terminal afterwards)
setx ALPACA_API_KEY "your-key-id"
setx ALPACA_API_SECRET "your-secret-key"
```

**macOS / Linux / Git Bash:**
```bash
export ALPACA_API_KEY="your-key-id"
export ALPACA_API_SECRET="your-secret-key"
# To persist, add the two export lines to ~/.bashrc or ~/.zshrc
```

If the variables are not set, the bot exits immediately with a clear error message.

> **Tip:** `config_template.py` is provided as a starting point. If you copy it to a local
> `config.py`, that file is already git-ignored so your keys stay off GitHub.

### Step 4: Choose Your Mode

In `alpaca_trader.py`, set ONE block to `True`:

```python
if False:  # Single symbol
if False:  # Independent mirror
if True:   # ← OPPOSITE MODE (default, recommended for beginners)
if False:  # Sync mode
```

### Step 5: Run the Bot

```bash
python alpaca_trader.py
```

**Expected output:**
```
2024-01-15 10:30:45 - INFO - Connected to Alpaca (Paper Trading)
2024-01-15 10:30:45 - INFO - Account status: ACTIVE | Buying power: $100,000.00
2024-01-15 10:30:46 - INFO - ✓ USO trader initialized (TP: 2.0x)
2024-01-15 10:30:46 - INFO - ✓ UNG trader initialized (TP: 2.0x)
2024-01-15 10:30:47 - INFO - === Starting 2 traders in MIRROR MODE: opposite ===
2024-01-15 10:30:47 - INFO - [Trader 0] Snapshot: $75.3200 | Waiting for next tick...
2024-01-15 10:30:47 - INFO - [Trader 1] Snapshot: $6.5095 | Waiting for next tick...
2024-01-15 10:30:48 - INFO - [Trader 0] First tick UP ($75.3245 > $75.3200) → Opening BUY
2024-01-15 10:30:48 - INFO - [Trader 0] Position opened: LONG @ $75.3245
2024-01-15 10:30:48 - INFO - [Trader 1] First tick DOWN ($6.5088 <= $6.5095) → Opening SELL (short)
2024-01-15 10:30:48 - INFO - [Trader 1] Position opened: SHORT @ $6.5088
```

### Step 6: Stop the Bot

Press **Ctrl+C** — all positions are closed gracefully.

---

## Parameters & Configuration

### Essential Parameters

#### Take Profit Multiplier
```python
take_profit_multiplier = 2.0  # Options: 1.5, 2.0, 2.5, 3.0
```

| Value | Profit/Trade | Frequency | Best For |
|-------|--------------|-----------|----------|
| 1.5 | Small | Very frequent | Learning |
| 2.0 | Medium | Balanced | Production ⭐ |
| 2.5 | Large | Less frequent | Aggressive |

#### Symbols Available on Alpaca

```python
# USO   - WTI Oil ETF
# UNG   - Natural Gas ETF
# GLD   - Gold ETF
# SLV   - Silver ETF
# SPY   - S&P 500 ETF
# QQQ   - Nasdaq-100 ETF
```

#### Paper Mode

```python
paper = True   # True = paper account, False = live (REAL MONEY!)
```

⚠️ **Only set to `False` after extensive paper testing!**

---

## Expected Performance

Performance depends heavily on market volatility and number of shares traded. With 1 share per trade (minimum):

- **Single symbol (USO), 2.0x multiplier:** ~12-15 trades/day, $0.02/trade = ~$0.30/day
- **Scale up:** With 10 shares per trade = ~$3.00/day, ~$60/month
- **Mirror mode:** ~2x the above across both symbols

The primary goal of paper trading is not profit amounts but verifying the strategy works reliably. Then scale up quantity once you're confident.

---

## Best Practices

1. **Start on paper always** — 2-4 weeks minimum before any live trading
2. **Trade during liquid hours** — 10:00 AM – 3:30 PM ET for tightest spreads on ETFs
3. **Start conservative** — 1 share, 1.5x multiplier, single symbol
4. **Don't change settings constantly** — test one configuration for at least 1 week
5. **Log everything** — use `LOG_TO_FILE = True` to analyse performance

---

## Troubleshooting

### Connection Fails
- Verify API_KEY and API_SECRET (no extra spaces)
- Confirm you're using Paper keys with `PAPER = True`
- Check Alpaca status: https://status.alpaca.markets

### Authentication Error (403)
- Paper and Live API keys are different — make sure you're using Paper keys

### No Trades Executing / Only HOLD
- This is normal — the bot waits for price to move enough
- Confirm the market is open (9:30 AM – 4:00 PM ET, Mon-Fri)
- Try enabling DEBUG logging to see more detail

### Market Closed Warning
- The bot automatically pauses when market is closed and resumes at open

### Order Rejected
- Confirm paper account has buying power (default $100,000)
- Check that short selling is enabled for the symbol in your account

---

## Files Included

| File | Purpose |
|------|---------|
| `alpaca_trader.py` | Main trading bot (complete) |
| `config.py` | Your configuration — **credentials go here** |
| `config_template.py` | Blank configuration template |
| `COMPLETE_SYSTEM_GUIDE.md` | **THIS FILE** - Full overview |
| `MIRROR_TRADING_GUIDE.md` | Mode explanations |
| `TAKE_PROFIT_MULTIPLIER_GUIDE.md` | Parameter guide |
| `TAKE_PROFIT_QUICK_REFERENCE.md` | Quick lookup |
| `THREE_CONDITIONS_EXPLAINED.md` | Logic breakdown |
| `IMPLEMENTATION_VERIFICATION.md` | Technical details |

---

## Next Steps

1. **Create** Alpaca paper account at https://app.alpaca.markets
2. **Generate** Paper Trading API keys
3. **Fill in** `config.py` with API_KEY and API_SECRET
4. **Install** library: `pip install alpaca-trade-api`
5. **Run** on paper: `python alpaca_trader.py`
6. **Analyze** results and optimize parameters
7. **Go live** only after weeks of successful paper testing

---

**Good luck!** The bot will handle the rest. 🚀
