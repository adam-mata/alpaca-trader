# Alpaca Trader Configuration Template
# Copy this file to config.py and customize for your needs.

# ============================================================================
# CREDENTIALS
# ============================================================================
# Where to find your API keys:
#   1. Go to https://app.alpaca.markets
#   2. Switch to "Paper Trading" mode (toggle in the top-right corner)
#   3. Click "Overview" → "Your API Keys" → "Regenerate"
#   4. Copy the API Key ID and Secret Key below
# ============================================================================

API_KEY = ""        # ← Paste your Paper Trading API Key ID here
API_SECRET = ""     # ← Paste your Paper Trading Secret Key here

PAPER_MODE = True   # Always start with paper (demo) trading!

# ============================================================================
# TRADING MODE SELECTION
# ============================================================================
TRADING_MODE = "INDEPENDENT"
# Options:
#   "SINGLE"       - Trade one symbol only
#   "INDEPENDENT"  - Multiple symbols, each trades independently
#   "OPPOSITE"     - Hedge mode: one LONG while other SHORT
#   "SYNC"         - Sync mode: both symbols move same direction

# ============================================================================
# SYMBOLS TO TRADE
# ============================================================================
SYMBOLS = ["USO", "UNG"]   # WTI Oil ETF + Natural Gas ETF

# Available ETF symbols on Alpaca:
#   USO   - United States Oil Fund ETF       (tracks WTI Crude Oil)
#   UNG   - United States Natural Gas Fund ETF
#   GLD   - SPDR Gold Shares ETF
#   SLV   - iShares Silver Trust ETF
#   SPY   - S&P 500 ETF
#   QQQ   - Nasdaq-100 ETF

# ============================================================================
# RISK MANAGEMENT
# ============================================================================
MAX_DAILY_LOSS = 100       # Stop trading if daily loss exceeds this (USD)
MAX_DAILY_PROFIT = 500     # Close all positions if daily profit reaches this (USD)
QUANTITY = 1               # Shares per trade (1 = minimum, safest for learning)

# ============================================================================
# STRATEGY PARAMETERS
# ============================================================================
REVERSAL_TRIGGER = 1.0         # Trigger reversal at -1 spread
TAKE_PROFIT_MULTIPLIER = 1.5   # Take profit at +1.5 spread (2.0 recommended)
PRICE_CHECK_INTERVAL = 1       # Check price every N seconds
TRADE_WAIT_INTERVAL = 2        # Wait N seconds between trades

# ============================================================================
# LOGGING
# ============================================================================
LOG_LEVEL = "INFO"         # DEBUG, INFO, WARNING, ERROR
LOG_TO_FILE = False
LOG_FILE = "trading_log.txt"

# ============================================================================
# QUICK START PRESETS
# ============================================================================

"""
PRESET 1: LEARNING (Single Symbol, Paper)
---
TRADING_MODE = "SINGLE"
SYMBOLS = ["USO"]
MAX_DAILY_LOSS = 50
QUANTITY = 1
LOG_LEVEL = "DEBUG"

PRESET 2: TESTING (Independent, Paper)
---
TRADING_MODE = "INDEPENDENT"
SYMBOLS = ["USO", "UNG"]
MAX_DAILY_LOSS = 100
QUANTITY = 1
LOG_LEVEL = "INFO"

PRESET 3: HEDGING (Opposite, Paper)
---
TRADING_MODE = "OPPOSITE"
SYMBOLS = ["USO", "UNG"]
MAX_DAILY_LOSS = 150
QUANTITY = 1
LOG_LEVEL = "INFO"

PRESET 4: AGGRESSIVE (Sync, Paper)
---
TRADING_MODE = "SYNC"
SYMBOLS = ["USO", "UNG"]
MAX_DAILY_LOSS = 200
QUANTITY = 5
LOG_LEVEL = "INFO"

PRESET 5: LIVE TRADING (Conservative) — ⚠️ REAL MONEY!
---
PAPER_MODE = False
TRADING_MODE = "OPPOSITE"
SYMBOLS = ["USO"]
MAX_DAILY_LOSS = 50
QUANTITY = 1
LOG_LEVEL = "INFO"
"""

# ============================================================================
# HOW TO USE THIS FILE
# ============================================================================

"""
1. Copy this file:
   cp config_template.py config.py

2. Fill in API_KEY and API_SECRET in config.py

3. In alpaca_trader.py, import with:

   from config import *

   mirrored = MirroredTrader(
       api_key=API_KEY,
       api_secret=API_SECRET,
       symbols=SYMBOLS,
       mirror_mode=TRADING_MODE,
       paper=PAPER_MODE,
       take_profit_multiplier=TAKE_PROFIT_MULTIPLIER
   )

4. Done! Change only config.py to switch modes.
"""
