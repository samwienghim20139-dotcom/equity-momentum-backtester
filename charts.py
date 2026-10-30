
from pathlib import Path

import pandas as pd
import matplotlib.pyplot as plt

from config import INITIAL_CAPITAL

RESULTS_DIR = Path("results")
RESULTS_DIR.mkdir(exist_ok=True)

# Load backtest results.
file_path = RESULTS_DIR / "daily_results.csv"

if not file_path.exists():
    raise FileNotFoundError(
        "daily_results.csv not found. Run python backtest.py first."
    )

data = pd.read_csv(
    file_path,
    index_col="date",
    parse_dates=True,
).sort_index()

# Build the equity curves.
strategy_equity = data["portfolio_value"]

benchmark_equity = (
    INITIAL_CAPITAL
    * (1 + data["benchmark_return"]).cumprod()
)

# Include starting capital when calculating drawdowns.
strategy_with_start = pd.concat([
    pd.Series([INITIAL_CAPITAL], index=[
        strategy_equity.index[0] - pd.Timedelta(days=1)
    ]),
    strategy_equity,
])

benchmark_with_start = pd.concat([
    pd.Series([INITIAL_CAPITAL], index=[
        benchmark_equity.index[0] - pd.Timedelta(days=1)
    ]),
    benchmark_equity,
])

strategy_drawdown = (
    strategy_with_start
    / strategy_with_start.cummax()
    - 1
)

benchmark_drawdown = (
    benchmark_with_start
    / benchmark_with_start.cummax()
    - 1
)

# Calculate monthly returns.
monthly_strategy = (
    (1 + data["net_return"])
    .groupby(data.index.to_period("M"))
    .prod() - 1
)

monthly_benchmark = (
    (1 + data["benchmark_return"])
    .groupby(data.index.to_period("M"))
    .prod() - 1
)

monthly_data = pd.DataFrame({
    "Momentum Strategy": monthly_strategy,
    "SPY": monthly_benchmark,
})

monthly_data.index = monthly_data.index.to_timestamp()

# --------------------------------------------------
# Chart 1: Equity Curve
# --------------------------------------------------

plt.figure(figsize=(12, 6))

plt.plot(
    strategy_equity.index,
    strategy_equity,
    label="Momentum Strategy",
)

plt.plot(
    benchmark_equity.index,
    benchmark_equity,
    label="SPY Benchmark",
)

plt.title("Equity Curve: Momentum Strategy vs SPY")
plt.xlabel("Date")
plt.ylabel("Portfolio Value (USD)")
plt.legend()
plt.grid(True, alpha=0.3)
plt.tight_layout()

plt.savefig(
    RESULTS_DIR / "equity_curve.png",
    dpi=150,
)

plt.show()

# --------------------------------------------------
# Chart 2: Drawdown
# --------------------------------------------------

plt.figure(figsize=(12, 6))

plt.plot(
    strategy_drawdown.index,
    strategy_drawdown * 100,
    label="Momentum Strategy",
)

plt.plot(
    benchmark_drawdown.index,
    benchmark_drawdown * 100,
    label="SPY Benchmark",
)

plt.title("Portfolio Drawdown: Momentum Strategy vs SPY")
plt.xlabel("Date")
plt.ylabel("Drawdown (%)")
plt.legend()
plt.grid(True, alpha=0.3)
plt.tight_layout()

plt.savefig(
    RESULTS_DIR / "drawdown.png",
    dpi=150,
)

plt.show()

# --------------------------------------------------
# Chart 3: Monthly Returns
# --------------------------------------------------

plt.figure(figsize=(12, 6))

plt.plot(
    monthly_data.index,
    monthly_data["Momentum Strategy"] * 100,
    label="Momentum Strategy",
)

plt.plot(
    monthly_data.index,
    monthly_data["SPY"] * 100,
    label="SPY Benchmark",
)

plt.axhline(0, linewidth=0.8)

plt.title("Monthly Returns: Momentum Strategy vs SPY")
plt.xlabel("Date")
plt.ylabel("Monthly Return (%)")
plt.legend()
plt.grid(True, alpha=0.3)
plt.tight_layout()

plt.savefig(
    RESULTS_DIR / "monthly_returns.png",
    dpi=150,
)

plt.show()

print("\nCharts saved successfully:")
print("- results/equity_curve.png")
print("- results/drawdown.png")
print("- results/monthly_returns.png")
