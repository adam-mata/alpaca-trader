# Alpaca Mirror Trading Guide

## Overview

The Alpaca trader supports **4 operating modes**:

1. **Single Symbol** - Trade one ETF (USO only)
2. **Independent Mirroring** - Multiple ETFs trade their own grids simultaneously
3. **Opposite Mirroring** (Hedging) - When one symbol is LONG, the other is SHORT
4. **Sync Mirroring** - Multiple symbols move in the same direction together

---

## Core Strategy (Applies to All Modes)

### The Grid Reversal Algorithm

```
1️⃣ ENTRY
   ├─ Initial: BUY @ entry price
   └─ Store: Bid-ask spread value

2️⃣ MONITORING
   ├─ Price drops by 1 SPREAD → REVERSE (close BUY, open SELL)
   └─ Price rises by 1.5 SPREAD → TAKE PROFIT (close position)

3️⃣ NEXT CYCLE
   ├─ Wait for first tick after close
   ├─ If DOWN: SELL new position
   └─ If UP: BUY new position

4️⃣ REPEAT
```

---

## Mode Details

### Mode 1: Single Symbol Trading

```python
trader = GridTrader(
    api_key="YOUR_KEY",
    api_secret="YOUR_SECRET",
    symbol="USO",          # WTI Oil ETF
    paper=True
)

if trader.initialize():
    trader.execute_strategy()
```

**Use Case:**
- Testing the strategy with one instrument
- Focused risk management
- Easiest to understand and debug

---

### Mode 2: Independent Mirroring

Each symbol trades **completely independently** using the same grid strategy.

```python
mirrored = MirroredTrader(
    api_key="YOUR_KEY",
    api_secret="YOUR_SECRET",
    symbols=["USO", "UNG"],    # WTI Oil ETF + Natural Gas ETF
    mirror_mode="independent",
    paper=True
)

if mirrored.initialize_all():
    mirrored.run_all()  # Runs both in parallel threads
```

**What happens:**
```
Time    USO                     UNG
----    ------                  ------
10:00   BUY @ $75.00            BUY @ $6.50
10:05   HOLD                    SELL @ $6.53 (reversed)
10:10   SELL @ $74.98           BUY @ $6.52
10:15   BUY @ $74.97 (TP hit)   TP hit, new BUY @ $6.52
```

**Use Case:**
- Diversify across multiple energy ETFs
- Uncorrelated instruments reduce total risk
- Each symbol generates its own returns

**Recommended Symbols:**
- `USO` (WTI Oil ETF)
- `UNG` (Natural Gas ETF)
- `GLD` (Gold ETF)
- `SLV` (Silver ETF)

---

### Mode 3: Opposite Mirroring (HEDGING) ⭐

**When USO goes LONG, UNG goes SHORT** (and vice versa).

```python
mirrored = MirroredTrader(
    api_key="YOUR_KEY",
    api_secret="YOUR_SECRET",
    symbols=["USO", "UNG"],
    mirror_mode="opposite",
    paper=True
)

if mirrored.initialize_all():
    mirrored.run_all()
```

**What happens:**
```
Time    USO                        UNG
----    ------                     ------
10:00   BUY @ $75.00               SELL @ $6.50
        (betting oil UP)            (betting gas DOWN)
10:05   Price drops to $74.98      Price rises to $6.53
        → REVERSE to SELL           → REVERSE to BUY
```

**Why This Works:** USO and UNG are **correlated** (~0.6-0.7) but occasionally diverge.

```
Scenario 1: Correlation Holds (70% probability)
├─ Small losses on one leg
├─ Offset by small gains on other
└─ Net: Small but positive (insurance premium)

Scenario 2: Correlation Breaks (rare event)
├─ One leg makes 2-3x profit
├─ Other leg loses moderately
└─ Net: Large profit ($5-20+ depending on shares traded)
```

**Use Case:**
- Advanced risk management
- Profit from energy market divergences
- Statistical arbitrage

---

### Mode 4: Sync Mirroring

Both symbols **always move in the same direction** simultaneously.

```python
mirrored = MirroredTrader(
    api_key="YOUR_KEY",
    api_secret="YOUR_SECRET",
    symbols=["USO", "UNG"],
    mirror_mode="sync",
    paper=True
)

if mirrored.initialize_all():
    mirrored.run_all()
```

**What happens:**
```
Time    USO                  UNG
----    ------               ------
10:00   BUY @ $75            BUY @ $6.50
        (both betting UP)    (both betting UP)
10:10   TP hit, new SELL     TP hit, new SELL
        (both betting DOWN)  (both betting DOWN)
```

**Use Case:**
- Leverage directional bias across correlated instruments
- Bullish/bearish energy outlook
- Higher risk/reward

---

## Quick Start Guide

### Step 1: Get Alpaca Paper Account
1. Go to [https://app.alpaca.markets](https://app.alpaca.markets)
2. Sign in and switch to **Paper Trading**
3. Go to Overview → API Keys → Regenerate
4. Copy your **API Key ID** and **Secret Key**

### Step 2: Install Dependencies
```bash
pip install alpaca-trade-api
```

### Step 3: Configure Credentials
Open `config.py`:
```python
API_KEY = "YOUR_KEY_ID"       # Your actual key
API_SECRET = "YOUR_SECRET"    # Your actual secret
PAPER_MODE = True             # Always test on paper first!
```

### Step 4: Choose Your Mode
In `alpaca_trader.py`, set ONE block to `True`:

```python
if False:  # ← Single symbol
if False:  # ← Independent mirror
if True:   # ← Run THIS one (opposite mode - recommended)
if False:  # ← Sync mode
```

### Step 5: Run It
```bash
python alpaca_trader.py
```

Expected output:
```
2024-01-15 10:30:45 - INFO - Connected to Alpaca (Paper Trading)
2024-01-15 10:30:45 - INFO - Account status: ACTIVE | Buying power: $100,000.00
2024-01-15 10:30:46 - INFO - ✓ USO trader initialized (TP: 2.0x)
2024-01-15 10:30:46 - INFO - ✓ UNG trader initialized (TP: 2.0x)
2024-01-15 10:30:47 - INFO - === Starting 2 traders in MIRROR MODE: opposite ===
2024-01-15 10:30:48 - INFO - [Trader 0] USO: $75.3245 | Entry: $75.3000 | Change: +$0.0245
2024-01-15 10:30:48 - INFO - [Trader 1] UNG: $6.5142 | Entry: $6.5100 | Change: +$0.0042
```

---

## Risk Management Settings

### Daily Loss Limit
```python
MAX_LOSS_PER_DAY = 100  # Stop trading if lose $100

if daily_loss > MAX_LOSS_PER_DAY:
    logger.warning("Daily loss limit hit - stopping")
    mirrored.stop_all()
```

### Daily Profit Target
```python
DAILY_PROFIT_TARGET = 500  # Close all when up $500

if daily_profit > DAILY_PROFIT_TARGET:
    logger.info("Daily target hit - closing all")
    mirrored.stop_all()
```

### Position Size
The script uses **1 share minimum** by default. To increase:

```python
# In GridTrader.initialize(), after getting symbol_info:
self.qty = 10  # 10 shares per trade instead of 1
```

Or set `QUANTITY = 10` in `config.py`.

---

## Common Issues & Solutions

| Issue | Solution |
|-------|----------|
| "Connection failed" | Check API_KEY and API_SECRET |
| "403 Forbidden" | Ensure you're using Paper keys with `PAPER = True` |
| No trades executing | Market might be closed (9:30 AM - 4:00 PM ET) |
| Threads hang | Press Ctrl+C to gracefully shutdown |
| "Symbol not found" | Use valid tickers: USO, UNG, GLD, SLV |
| Order rejected | Check paper account has buying power |

---

## Recommended Settings

### For Learning (Paper)
```python
symbols=["USO"]              # Single symbol
mirror_mode="independent"    # Simplest logic
quantity=1                   # 1 share per trade
```

### For Testing (Paper)
```python
symbols=["USO", "UNG"]       # Two symbols
mirror_mode="independent"    # Proven strategy
quantity=1                   # Small positions
```

### For Production (Paper then Live)
```python
symbols=["USO", "UNG"]       # Diversified
mirror_mode="opposite"       # Hedged approach
quantity=5                   # Scaled positions
MAX_DAILY_LOSS=50            # Hard stop-loss
```

---

## Symbol Reference (Alpaca ETFs)

| Symbol | Asset | Typical Spread | Best Hours (ET) |
|--------|-------|----------------|-----------------|
| USO | WTI Oil ETF | $0.01 | 10:00 AM – 3:30 PM |
| UNG | Natural Gas ETF | $0.01-$0.03 | 10:00 AM – 3:30 PM |
| GLD | Gold ETF | $0.01 | 10:00 AM – 3:30 PM |
| SLV | Silver ETF | $0.01 | 10:00 AM – 3:30 PM |
| SPY | S&P 500 ETF | $0.01 | Any market hours |
| QQQ | Nasdaq-100 ETF | $0.01 | Any market hours |

---

## Market Hours

Alpaca trades US equities. The market is open:
```
Monday – Friday: 9:30 AM – 4:00 PM Eastern Time

The bot automatically:
- Waits if started before market open
- Pauses and closes positions at market close
- Resumes next trading day when market opens
```

---

## Performance Expectations

### Independent Mode (USO only, 1 share)
- **Daily Trades:** ~12-15
- **Profit/Trade:** ~$0.02 (2.0x multiplier, $0.01 spread)
- **Daily Income:** ~$0.24-0.30
- **Monthly:** ~$5-6 (scale with `QUANTITY` to increase)

### Opposite Mode (Hedging, 1 share each)
- **Net daily:** Slightly positive most days
- **Big wins:** When USO/UNG correlation breaks
- **Max loss:** Very controlled due to hedging

### Sync Mode (1 share each)
- **Win Rate:** Depends on energy market direction
- **Risk:** 2x compared to single symbol

---

## Tips for Success

1. **Start with independent mode** — understand single symbol first
2. **Run on paper for 2-4 weeks** — see real performance
3. **Log all trades** — analyse what works
4. **Trade during liquid hours** — 10:00 AM–3:30 PM ET for tightest spreads
5. **Add risk limits** — never trade without daily stops
6. **Scale gradually** — increase `QUANTITY` only after consistent results

---

**Remember:** This is a paper/demo strategy for learning. Always test thoroughly on paper before live trading. Start small!
