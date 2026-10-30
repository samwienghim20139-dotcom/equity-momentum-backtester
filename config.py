# config.py
# Configuration for the Equity Momentum Backtester

# 1. Stocks selected for research
TICKERS = [
    "V",       # Visa
    "MA",      # Mastercard
    "GOOGL",   # Alphabet (Google)
    "TCEHY",   # Tencent ADR
    "SPGI",    # S&P Global
    "ARM",     # Arm Holdings
    "CRCL",    # Circle Internet Group
    "BKNG",    # Booking Holdings
    "MSFT",    # Microsoft
    "AAPL",    # Apple
]

# SpaceX is excluded because it is privately held
# and has no publicly traded stock ticker.

# 2. Benchmark
BENCHMARK = "SPY"

# 3. Historical testing period
START_DATE = "2015-01-01"

# The end date is exclusive in our data-download code.
# This includes available data through 31 December 2025.
END_DATE = "2026-01-01"

# 4. Momentum strategy settings
LOOKBACK_DAYS = 252
SKIP_RECENT_DAYS = 21

# Select the top 3 eligible stocks
TOP_N = 3

# Rebalance once per month
REBALANCE_FREQUENCY = "ME"

# 5. Portfolio settings
INITIAL_CAPITAL = 10_000

# Illustrative one-way transaction cost assumption.
# 0.001 = 0.10% per dollar traded.
TRANSACTION_COST = 0.001
