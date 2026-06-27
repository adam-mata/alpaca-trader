# Take Profit Multiplier Parameter Guide

## Overview

The `take_profit_multiplier` parameter controls **how much profit you want to take** before closing a position and starting the next cycle.

```
Default: 1.5
Meaning: Close the position when price rises by 1.5 × spread value
```

---

## How It Works

### The Formula

```
TAKE PROFIT TRIGGER = Entry Price + (take_profit_multiplier × spread_value)

Example (USO, spread = $0.01):
├─ If multiplier = 1.5: TP at entry + $0.015
├─ If multiplier = 2.0: TP at entry + $0.020
└─ If multiplier = 2.5: TP at entry + $0.025
```

### Visual

```
Price
  ↑
  │
  ├─ Entry + 2.5×spread ←── [MOST AGGRESSIVE] TP here
  │
  ├─ Entry + 2.0×spread ←── [MODERATE] TP here  ✓ RECOMMENDED
  │
  ├─ Entry + 1.5×spread ←── [CONSERVATIVE] TP here  (default)
  │
  ├─ Entry (0.0)
  │
  └─ Entry - 1.0×spread ←── REVERSAL triggers here
     ↓
   Price drops by 1 spread
```

---

## Parameter Options

### 1️⃣ CONSERVATIVE (1.2 - 1.5)

```python
take_profit_multiplier=1.5
```

**Characteristics:**
- Small profit per trade (~$0.015/share on USO)
- Many trades per day (more frequent)
- Lower risk per trade
- Total profit from many small wins

**Best For:** Learning/testing, low volatility periods, risk-averse traders.

**Example (USO, spread = $0.01):**
```
Entry:      $75.00
TP Trigger: $75.00 + (1.5 × $0.01) = $75.015
Profit:     $0.015 per share
Daily:      ~20 trades × $0.015 = $0.30 (1 share)
            Scale with QUANTITY to increase
```

---

### 2️⃣ MODERATE (1.8 - 2.0) ⭐ RECOMMENDED

```python
take_profit_multiplier=2.0
```

**Characteristics:**
- Medium profit per trade (~$0.02/share on USO)
- Regular trades (balanced frequency)
- Good risk/reward ratio
- Standard professional setting

**Best For:** Production trading, most market conditions, consistent performance.

**Example (USO, spread = $0.01):**
```
Entry:      $75.00
TP Trigger: $75.00 + (2.0 × $0.01) = $75.02
Profit:     $0.02 per share
Daily:      ~12 trades × $0.02 = $0.24 (1 share)
```

---

### 3️⃣ AGGRESSIVE (2.5 - 3.0)

```python
take_profit_multiplier=2.5
```

**Characteristics:**
- Large profit per trade (~$0.025/share on USO)
- Fewer, bigger moves (less frequent)
- Higher conviction per trade

**Best For:** High volatility markets, experienced traders, larger positions.

**Example (USO, spread = $0.01):**
```
Entry:      $75.00
TP Trigger: $75.00 + (2.5 × $0.01) = $75.025
Profit:     $0.025 per share
Daily:      ~8 trades × $0.025 = $0.20 (1 share)
```

---

## Setting the Parameter

### Option 1: Single Symbol

```python
trader = GridTrader(
    api_key="YOUR_KEY",
    api_secret="YOUR_SECRET",
    symbol="USO",
    paper=True,
    take_profit_multiplier=2.0  # ← Set here
)

if trader.initialize():
    trader.execute_strategy()
```

### Option 2: Mirrored Trading

```python
mirrored = MirroredTrader(
    api_key="YOUR_KEY",
    api_secret="YOUR_SECRET",
    symbols=["USO", "UNG"],
    mirror_mode="independent",
    paper=True,
    take_profit_multiplier=2.0  # ← Set here, applies to ALL symbols
)

if mirrored.initialize_all():
    mirrored.run_all()
```

### Option 3: Configuration File

Edit `config.py`:
```python
TAKE_PROFIT_MULTIPLIER = 2.0
```

Then in your script:
```python
from config import TAKE_PROFIT_MULTIPLIER

mirrored = MirroredTrader(
    api_key=API_KEY,
    api_secret=API_SECRET,
    symbols=SYMBOLS,
    mirror_mode=TRADING_MODE,
    paper=PAPER_MODE,
    take_profit_multiplier=TAKE_PROFIT_MULTIPLIER
)
```

---

## Impact Analysis

### Profit per Trade vs Frequency

```
Multiplier  TP Distance  Daily Trades  Profit/Share  Est. Daily (1 share)
──────────  ───────────  ────────────  ────────────  ────────────────────
1.2         $0.012       25            $0.012        $0.30
1.5         $0.015       20            $0.015        $0.30
2.0         $0.020       12            $0.020        $0.24
2.5         $0.025       8             $0.025        $0.20
3.0         $0.030       6             $0.030        $0.18

(Based on USO with $0.01 spread)
```

**Key Insight:** Lower multiplier = more trades, smaller profits.  
Higher multiplier = fewer trades, larger profits.  
Total daily profit is roughly similar — but different trading styles.

---

## Choosing Your Setting

### Decision Tree

```
                    Choose TP Multiplier
                           ↓
        ┌────────────────────┼────────────────────┐
        ↓                    ↓                    ↓
   Learning/Test?    Balanced Trading?    Aggressive?
        ↓                    ↓                    ↓
   1.5 or 1.2           2.0 (BEST)            2.5-3.0
```

### Quick Recommendations

| Scenario | Setting | Reason |
|----------|---------|--------|
| **Learning** | 1.5 | Small trades, quick feedback |
| **Paper Testing** | 2.0 | Standard, realistic setting |
| **Production** | 2.0 | Best risk/reward balance |
| **High Volatility** | 2.5 | Capture larger moves |
| **Low Volatility** | 1.5 | Smaller target needed |
| **Small Account** | 1.5 | Quick profits more important |
| **Large Account** | 2.5 | Bigger moves, less stress |

---

## Monitoring the Parameter

When initializing, you'll see:

```
[Trader 0] Symbol:          USO
[Trader 0] Spread:          $0.0100
[Trader 0] TP Multiplier:   2.0x (TP at +$0.0200)
```

---

## Best Practices

1. **Start Conservative** (1.5) — test strategy, understand the market, build confidence
2. **Move to Moderate** (2.0) — better risk/reward, recommended for most
3. **Only Go Aggressive** (2.5+) — with experience and in favourable conditions
4. **Test Different Values** — run paper for 1-2 weeks with each setting
5. **Log Everything** — track which multiplier produced best results

---

## Common Mistakes

❌ **Too High (3.0+):** Few trades, long waits, higher risk, market can reverse before TP.

❌ **Too Low (1.0):** Trades too frequently, profits too small relative to commissions/slippage.

✅ **Sweet Spot (2.0):** Good balance, clear price moves, professional standard.

---

## Summary

| Aspect | Impact |
|--------|--------|
| **1.5** | Conservative, frequent, small profits |
| **2.0** | Balanced, standard, RECOMMENDED ⭐ |
| **2.5+** | Aggressive, rare, large profits |

**Default:** 1.5  
**Recommended:** 2.0  
**Change it:** `take_profit_multiplier=YOUR_VALUE`
