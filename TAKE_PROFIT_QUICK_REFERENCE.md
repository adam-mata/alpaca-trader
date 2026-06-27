# Take Profit Multiplier - Quick Reference

## Change From 1.5 to 2.0 (Or Any Value)

### Single Symbol Mode

```python
trader = GridTrader(
    api_key="YOUR_KEY",
    api_secret="YOUR_SECRET",
    paper=True,
    take_profit_multiplier=2.0  # ← CHANGE THIS (default: 1.5)
)

if trader.initialize():
    trader.execute_strategy()
```

### Mirrored Mode

```python
mirrored = MirroredTrader(
    api_key="YOUR_KEY",
    api_secret="YOUR_SECRET",
    symbols=["USO", "UNG"],
    mirror_mode="independent",
    paper=True,
    take_profit_multiplier=2.0  # ← CHANGE THIS (default: 1.5)
)

if mirrored.initialize_all():
    mirrored.run_all()
```

---

## What Each Value Means

```
take_profit_multiplier=1.2  → Close when price rises 1.2 × spread
take_profit_multiplier=1.5  → Close when price rises 1.5 × spread (DEFAULT)
take_profit_multiplier=2.0  → Close when price rises 2.0 × spread ⭐ BEST
take_profit_multiplier=2.5  → Close when price rises 2.5 × spread
take_profit_multiplier=3.0  → Close when price rises 3.0 × spread
```

---

## Example Conversions

### USO (Spread = $0.01)

| Multiplier | Formula | TP Price | From Entry | Profit/Share |
|-----------|---------|----------|-----------|-------------|
| 1.5 | Entry + (1.5×$0.01) | $75.015 | $75.00 | +$0.015 |
| 2.0 | Entry + (2.0×$0.01) | $75.020 | $75.00 | +$0.020 ✓ |
| 2.5 | Entry + (2.5×$0.01) | $75.025 | $75.00 | +$0.025 |

### UNG (Spread = $0.01)

| Multiplier | Formula | TP Price | From Entry | Profit/Share |
|-----------|---------|----------|-----------|-------------|
| 1.5 | Entry + (1.5×$0.01) | $6.515 | $6.50 | +$0.015 |
| 2.0 | Entry + (2.0×$0.01) | $6.520 | $6.50 | +$0.020 ✓ |
| 2.5 | Entry + (2.5×$0.01) | $6.525 | $6.50 | +$0.025 |

---

## Impact on Trading

```
MULTIPLIER    FREQUENCY    PROFIT/SHARE    STYLE
─────────────────────────────────────────────────
1.2           ★★★★★       $0.012          Scalping
1.5           ★★★★☆       $0.015          Conservative
2.0           ★★★☆☆       $0.020          Balanced ⭐
2.5           ★★☆☆☆       $0.025          Aggressive
3.0           ★☆☆☆☆       $0.030          Very Aggressive
```

---

## Where to Find It in Code

### Location 1: GridTrader class initialization
```python
def __init__(self, api_key, api_secret, symbol="USO", paper=True,
             trader_id=0, take_profit_multiplier=1.5):  # ← HERE
```

### Location 2: In execute_strategy (automatic usage)
```python
elif price_change > self.take_profit_multiplier * self.spread_value:
    # TP triggered — no need to change this, uses your parameter
```

### Location 3: MirroredTrader class initialization
```python
def __init__(self, api_key, api_secret, symbols=None, mirror_mode="independent",
             paper=True, take_profit_multiplier=1.5):  # ← HERE
```

---

## Configuration File Method

### Edit config.py directly

```python
TAKE_PROFIT_MULTIPLIER = 2.0  # Change from 1.5 to 2.0
```

### Use in your script

```python
from config import TAKE_PROFIT_MULTIPLIER

mirrored = MirroredTrader(
    api_key=API_KEY,
    api_secret=API_SECRET,
    symbols=SYMBOLS,
    mirror_mode=TRADING_MODE,
    paper=PAPER_MODE,
    take_profit_multiplier=TAKE_PROFIT_MULTIPLIER  # Reads from config
)
```

---

## Log Output Examples

### With multiplier=1.5 (default)
```
[Trader 0] TP Multiplier: 1.5x (TP at +$0.0150)
[Trader 0] 🎯 CONDITION 2 - TAKE PROFIT: Price rose $0.0152 (>$0.0150)
```

### With multiplier=2.0
```
[Trader 0] TP Multiplier: 2.0x (TP at +$0.0200)
[Trader 0] 🎯 CONDITION 2 - TAKE PROFIT: Price rose $0.0203 (>$0.0200)
```

### With multiplier=2.5
```
[Trader 0] TP Multiplier: 2.5x (TP at +$0.0250)
[Trader 0] 🎯 CONDITION 2 - TAKE PROFIT: Price rose $0.0251 (>$0.0250)
```

---

## Testing Recommendations

1. **Week 1:** Default 1.5 — understand baseline, get comfortable
2. **Week 2:** Try 2.0 — better profit per trade, more patient waiting
3. **Week 3:** Try 2.5 — see if aggressive works, compare results
4. **Week 4:** Choose best — stick with what worked

---

## Recommended Values

| Goal | Setting | Notes |
|------|---------|-------|
| **Learning** | 1.5 | Default, safe, frequent feedback |
| **Production** | 2.0 | Best balance, professional ⭐ |
| **Aggressive** | 2.5 | For experienced traders |
| **Scalping** | 1.2 | Many small trades |
| **Conservative** | 1.5 | Traditional, slow & steady |

---

## Summary

**Question:** How do I change from 1.5 to 2.0?

**Answer:** Change this one parameter:
```python
take_profit_multiplier=2.0  # was: 1.5
```

**That's it!** Everything else adjusts automatically.
