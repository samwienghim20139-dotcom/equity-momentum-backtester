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

# 2. Diversifiers used in the portfolio when the strategy
# allocates capital away from the equity basket.
DIVERSIFICATION_ASSETS = [
    "GLD",  # Gold ETF
    "EDV",  # Long-duration U.S. Treasury ETF
]

# 3. Benchmark
BENCHMARK = "SPY"

# 4. Historical testing period
START_DATE = "2015-01-01"

# The end date is exclusive in our data-download code.
# This includes available data through 31 December 2025.
END_DATE = "2026-01-01"

# 5. Momentum strategy settings
LOOKBACK_DAYS = 252
SKIP_RECENT_DAYS = 21

# Select the top 3 eligible stocks
TOP_N = 3

# Rebalance once per month
REBALANCE_FREQUENCY = "ME"
BUY_AND_HOLD = False

# Weighting presets used after the momentum ranking is applied.
# These allow the strategy to allocate between the selected equities,
# gold and long-duration U.S. bonds without changing the stock-selection
# logic itself.
PORTFOLIO_ALLOCATION_PRESETS = {
    "equity_only": {"equity": 1.00, "gold": 0.00, "bond": 0.00},
    "equity_gold": {"equity": 0.80, "gold": 0.20, "bond": 0.00},
    "equity_bond": {"equity": 0.80, "gold": 0.00, "bond": 0.20},
    "equity_gold_bond": {"equity": 0.60, "gold": 0.20, "bond": 0.20},
}
DEFAULT_ALLOCATION = "equity_only"

# 6. Portfolio settings
INITIAL_CAPITAL = 10_000

# Illustrative one-way transaction cost assumption.
# 0.001 = 0.10% per dollar traded.
TRANSACTION_COST = 0.001
