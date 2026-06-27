# Three Monitoring Conditions - Explained

## The Strategy Loop

```
┌─────────────────────────────────────────────────────────────────┐
│ Every 1 second: Check price and apply ONE of three conditions  │
└─────────────────────────────────────────────────────────────────┘

                    Current Price Change
                            ↓
                 ┌──────────────────────┐
                 │  Is it < -1 SPREAD?  │
                 └──────────────────────┘
                      ↙           ↘
                    YES            NO
                     ↓             ↓
              ┌──────────────┐   ┌──────────────────────┐
              │ CONDITION 1: │   │ Is it > 1.5 SPREAD?  │
              │   REVERSE    │   └──────────────────────┘
              └──────────────┘       ↙           ↘
                     ↓              YES            NO
                 SELL ↔ BUY          ↓             ↓
            (Close & Reverse)  ┌──────────────┐  ┌──────────────┐
                     ↓         │ CONDITION 2: │  │ CONDITION 3: │
                  WAIT 2s      │ TAKE PROFIT  │  │     HOLD     │
                     ↓         └──────────────┘  └──────────────┘
               CONTINUE LOOP         ↓                  ↓
                                  CLOSE                WAIT
                              WAIT FOR TICK         1 SECOND
                              DECIDE NEXT        CONTINUE LOOP
                                 ↓
                            CONTINUE LOOP
```

---

## Detailed Breakdown

### CONDITION 1: REVERSAL (⚡)
```
IF: price_change < -1 × spread_value
THEN: REVERSE POSITION
  └─ Close current position (Alpaca: close_position)
  └─ Open opposite direction (BUY → SELL or SELL → BUY)
  └─ Reset entry price
  └─ Wait 2 seconds
  └─ Continue monitoring
```

**Example (USO, spread = $0.01):**
```
Entry:              $75.00
Reversal trigger:   $75.00 - $0.01 = $74.99
Current price:      $74.988 ← TRIGGERS CONDITION 1
Action:             Close BUY, Open SELL at $74.988
```

---

### CONDITION 2: TAKE PROFIT (🎯)
```
IF: price_change > X × spread_value  (X = take_profit_multiplier)
THEN: TAKE PROFIT (FINALIZE)
  └─ Close current position (profit locked)
  └─ Wait for next tick
  ├─ If next price is DOWN → Open SELL (short)
  └─ If next price is UP → Open BUY
  └─ Wait 2 seconds
  └─ Continue monitoring
```

**Example (USO, spread = $0.01, multiplier = 2.0):**
```
Entry:              $75.00
TP trigger:         $75.00 + (2.0 × $0.01) = $75.02
Current price:      $75.021 ← TRIGGERS CONDITION 2
Action:             Close BUY at $75.021 (+$0.021 profit/share)
Wait for tick...
Next tick:          $75.018 (DOWN) → Open SELL
```

---

### CONDITION 3: HOLD (⏸️)
```
IF: -1 × spread_value ≤ price_change ≤ X × spread_value
THEN: DO NOTHING (HOLD)
  └─ Continue monitoring
  └─ Wait 1 second
  └─ Check price again
```

**Example (USO, spread = $0.01, multiplier = 2.0):**
```
Entry:        $75.00
HOLD range:   -$0.01 to +$0.02
Current prices:
  $75.005  ← In range (HOLD)
  $74.995  ← In range (HOLD)
  $74.988  ← Below range (CONDITION 1)
  $75.022  ← Above range (CONDITION 2)
```

---

## Price Range Visualization

```
Price         State
Above
   ↑
$75.022       ▲ CONDITION 2 TRIGGERED 🎯
              │ (Take Profit)
$75.020 ══════╬════════════════════════
              │ HOLDING ZONE (Condition 3)
              │ No action, just wait...
$75.000 ══════╬════════════════════════ ← Entry Price
              │
$74.990 ══════╬════════════════════════
              │ HOLDING ZONE (Condition 3)
              │
$74.988       ▼ CONDITION 1 TRIGGERED ⚡
              │ (Reversal)
   ↓
Below

Legend:
  -1 SPREAD = $74.99 (reversal trigger)
  ENTRY = $75.00
  +2.0 SPREAD = $75.02 (TP trigger with 2.0x multiplier)
```

---

## Code Logic (if/elif/else)

```python
# Check all three conditions every second
if price_change < -self.spread_value:
    # CONDITION 1: Price dropped by 1 spread
    logger.warning("⚡ CONDITION 1 - REVERSAL TRIGGERED")
    self.reverse_position()
    time.sleep(2)
    continue

elif price_change > self.take_profit_multiplier * self.spread_value:
    # CONDITION 2: Price rose by X spreads
    logger.info("🎯 CONDITION 2 - TAKE PROFIT")
    self.close_position()
    # ... wait for tick, open new position ...
    time.sleep(2)

else:
    # CONDITION 3: Price in between
    logger.debug("⏸️ CONDITION 3 - HOLD")
    # Do nothing, just continue monitoring
    pass

time.sleep(1)  # Wait 1 second before next check
```

---

## Guaranteed Behaviour

✓ **Exactly ONE condition triggers per check**
- if/elif/else ensures only ONE action
- Mutually exclusive conditions
- No overlaps or conflicts

✓ **CONDITION 3 always happens unless 1 or 2 trigger**
- Default behaviour is to HOLD
- Continue monitoring every second
- Patient waiting for price action

✓ **Loop repeats continuously during market hours**
- Check price every 1 second
- Pauses automatically when market closes
- Never miss a trigger during open hours

---

## Monitoring Output Example

```
2024-01-15 10:30:48 - INFO - [Trader 0] USO: $75.0234 | Entry: $75.0000 | Change: +$0.0234
2024-01-15 10:30:48 - DEBUG - [Trader 0] ⏸️ CONDITION 3 - HOLD: No action needed
2024-01-15 10:30:49 - INFO - [Trader 0] USO: $75.0190 | Entry: $75.0000 | Change: +$0.0190
2024-01-15 10:30:49 - DEBUG - [Trader 0] ⏸️ CONDITION 3 - HOLD: No action needed
2024-01-15 10:30:50 - INFO - [Trader 0] USO: $74.9893 | Entry: $75.0000 | Change: -$0.0107
2024-01-15 10:30:50 - WARNING - [Trader 0] ⚡ CONDITION 1 - REVERSAL TRIGGERED!
2024-01-15 10:30:50 - INFO - [Trader 0] Reversing position (LONG → opposite)...
2024-01-15 10:30:52 - INFO - [Trader 0] Position opened: SHORT @ $74.9893
2024-01-15 10:30:53 - INFO - [Trader 0] USO: $74.9850 | Entry: $74.9893 | Change: -$0.0043
2024-01-15 10:30:53 - DEBUG - [Trader 0] ⏸️ CONDITION 3 - HOLD: No action needed
```

---

## Key Points

1. **CONDITION 1 (Reversal)** — Protects against larger losses by flipping direction at -1 spread
2. **CONDITION 2 (TP)** — Takes profits early by closing position at +X spread
3. **CONDITION 3 (Hold)** — The default state (99% of the time)

**99% of the time you're in CONDITION 3, patiently waiting for the market to move!**
