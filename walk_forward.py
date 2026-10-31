from pathlib import Path

import numpy as np
import pandas as pd

from config import (
    TICKERS,
    BENCHMARK,
    INITIAL_CAPITAL,
    TRANSACTION_COST,
)

# ============================================================
# WALK-FORWARD ROBUSTNESS TEST — CANDIDATE B
# ============================================================

# Candidate B: fixed parameters
LOOKBACK_DAYS = 504
SKIP_RECENT_DAYS = 5
TOP_N = 7

# Use earlier prices to calculate momentum before the test begins.
TEST_START = "2020-01-01"
TEST_END = "2026-01-01"  # Exclusive: ends on 31 Dec 2025.

PRICE_FILE = Path("data/prices.csv")
RESULTS_DIR = Path("results")

RESULTS_DIR.mkdir(parents=True, exist_ok=True)


# ============================================================
# 1. LOAD AND VALIDATE PRICES
# ============================================================

if not PRICE_FILE.exists():
    raise FileNotFoundError(
        f"Cannot find {PRICE_FILE}. "
        "Run your existing data_loader.py first."
    )

raw = pd.read_csv(PRICE_FILE)

# Support CSV files with either a Date column or a saved date index.
date_column = next(
    (c for c in raw.columns if str(c).strip().lower() in
     ["date", "datetime", "unnamed: 0"]),
    raw.columns[0],
)

raw[date_column] = pd.to_datetime(raw[date_column])
prices = raw.set_index(date_column)
prices.index.name = "Date"
prices = prices.sort_index()
prices = prices[~prices.index.duplicated(keep="last")]

required = list(dict.fromkeys(TICKERS + [BENCHMARK]))
missing = [ticker for ticker in required if ticker not in prices.columns]

if missing:
    raise ValueError(
        f"Missing columns in {PRICE_FILE}: {missing}. "
        "Check your downloaded price data."
    )

prices = prices[required].apply(pd.to_numeric, errors="coerce")

# Remove rows without a benchmark price.
prices = prices.loc[prices[BENCHMARK].notna()]

if prices.empty:
    raise ValueError("No usable price data was found.")

# We need enough historical prices to calculate momentum.
momentum = (
    prices[TICKERS].shift(SKIP_RECENT_DAYS)
    / prices[TICKERS].shift(LOOKBACK_DAYS)
    - 1
)

stock_returns = prices[TICKERS].pct_change(fill_method=None)
benchmark_returns = prices[BENCHMARK].pct_change(fill_method=None)

# Keep historical data for signal calculation, but only report
# performance inside the specified test window.
test_dates = prices.index[
    (prices.index >= pd.Timestamp(TEST_START))
    & (prices.index < pd.Timestamp(TEST_END))
]

if len(test_dates) == 0:
    raise ValueError(
        f"No price dates found between {TEST_START} and {TEST_END}."
    )

first_test_position = prices.index.get_loc(test_dates[0])

if first_test_position == 0:
    raise ValueError(
        "The test has no earlier trading day for signal calculation."
    )

print("Candidate B walk-forward robustness test")
print(f"Test period: {test_dates[0].date()} to {test_dates[-1].date()}")
print(f"Lookback: {LOOKBACK_DAYS} trading days")
print(f"Skip recent: {SKIP_RECENT_DAYS} trading days")
print(f"Top N: {TOP_N}")
print(f"Transaction cost: {TRANSACTION_COST:.3%}")
print()


# ============================================================
# 2. RUN THE STRATEGY CHRONOLOGICALLY
# ============================================================

weights = pd.Series(0.0, index=TICKERS)
portfolio_value = float(INITIAL_CAPITAL)
benchmark_value = float(INITIAL_CAPITAL)

daily_records = []
trade_records = []

previous_date = None

# Start from the trading day immediately before the test period.
# This allows the first test day to use the previous day's signal.
for i in range(first_test_position, len(prices)):

    date = prices.index[i]

    if date >= pd.Timestamp(TEST_END):
        break

    daily_stock_returns = stock_returns.loc[date]

    # Do not silently treat missing returns on held stocks as zero.
    held_stocks = weights[weights > 0].index
    missing_held_returns = [
        ticker for ticker in held_stocks
        if pd.isna(daily_stock_returns[ticker])
    ]

    if missing_held_returns:
        raise ValueError(
            f"Missing daily returns for held stocks on {date.date()}: "
            f"{missing_held_returns}. Inspect the price data before "
            "trusting the backtest."
        )

    daily_stock_returns = daily_stock_returns.fillna(0.0)

    # Return earned by yesterday's holdings.
    gross_return = float(
        (weights * daily_stock_returns).sum()
    )

    # Portfolio weights drift as share prices change.
    drifted_weights = weights * (1 + daily_stock_returns)
    drift_total = drifted_weights.sum()

    if drift_total > 0:
        drifted_weights = drifted_weights / drift_total
    else:
        drifted_weights = pd.Series(0.0, index=TICKERS)

    # Rebalance on the first trading day of each new month.
    # The signal comes from the previous trading day's prices,
    # so the strategy does not use the current day's closing price.
    is_first_test_day = date == test_dates[0]

    is_new_month = (
        previous_date is not None
        and (
            date.year != previous_date.year
            or date.month != previous_date.month
        )
    )

    should_rebalance = is_first_test_day or is_new_month

    turnover = 0.0
    trading_cost = 0.0
    selected_stocks = []

    if should_rebalance:

        # Previous trading day's momentum signal.
        signal_date = prices.index[i - 1]
        signal = momentum.loc[signal_date].dropna()

        # Rank stocks from strongest to weakest momentum.
        ranked = signal.sort_values(ascending=False)

        selected_stocks = [
            ticker for ticker in ranked.index[:TOP_N]
            if ticker in TICKERS
        ]

        if not selected_stocks:
            raise ValueError(
                f"No eligible stocks on {signal_date.date()}. "
                "Check whether enough historical data exists."
            )

        # Equal-weight the selected stocks.
        target_weights = pd.Series(0.0, index=TICKERS)
        target_weights.loc[selected_stocks] = 1.0 / len(selected_stocks)

        # One-way turnover: sum of absolute portfolio-weight changes.
        turnover = float(
            (target_weights - drifted_weights).abs().sum()
        )

        # Apply the transaction-cost assumption to portfolio value.
        trading_cost = turnover * TRANSACTION_COST

        trade_records.append({
            "Execution Date": date,
            "Signal Date": signal_date,
            "Selected Stocks": ", ".join(selected_stocks),
            "Turnover": turnover,
            "Transaction Cost": trading_cost,
        })

        weights = target_weights

    else:
        weights = drifted_weights

    # Apply the day's portfolio return and transaction costs.
    portfolio_value *= (1 + gross_return) * (1 - trading_cost)

    daily_return = (
        (1 + gross_return) * (1 - trading_cost) - 1
    )

    # Benchmark return for the same trading date.
    spy_return = benchmark_returns.loc[date]

    if pd.isna(spy_return):
        spy_return = 0.0

    benchmark_value *= 1 + float(spy_return)

    daily_records.append({
        "Date": date,
        "Return": daily_return,
        "Gross Return": gross_return,
        "Portfolio Value": portfolio_value,
        "Turnover": turnover,
        "Transaction Cost": trading_cost,
        "SPY Return": float(spy_return),
        "SPY Equity": benchmark_value,
    })

    previous_date = date


# ============================================================
# 3. SAVE DAILY RESULTS
# ============================================================

daily = pd.DataFrame(daily_records).set_index("Date")
trades = pd.DataFrame(trade_records)

daily.to_csv(RESULTS_DIR / "walk_forward_daily.csv", index_label="Date")
trades.to_csv(RESULTS_DIR / "walk_forward_trades.csv", index=False)


# ============================================================
# 4. CALCULATE PERFORMANCE METRICS
# ============================================================

def calculate_metrics(returns, starting_value=1.0):
    returns = pd.Series(returns).dropna()

    if len(returns) == 0:
        return {
            "Trading Days": 0,
            "Total Return": np.nan,
            "CAGR": np.nan,
            "Annual Volatility": np.nan,
            "Sharpe Ratio": np.nan,
            "Maximum Drawdown": np.nan,
            "Positive Days": np.nan,
        }

    equity = starting_value * (1 + returns).cumprod()

    total_return = float((1 + returns).prod() - 1)

    # Annualize using the actual calendar duration of the sample.
    calendar_days = max(
        (returns.index[-1] - returns.index[0]).days,
        1,
    )

    years = calendar_days / 365.25

    if years > 0:
        cagr = float((1 + total_return) ** (1 / years) - 1)
    else:
        cagr = np.nan

    annual_volatility = float(returns.std(ddof=1) * np.sqrt(252))

    if returns.std(ddof=1) > 0:
        sharpe = float(
            returns.mean() / returns.std(ddof=1) * np.sqrt(252)
        )
    else:
        sharpe = np.nan

    # Include the starting capital as the initial peak.
    equity_with_start = pd.concat([
        pd.Series([starting_value], index=[
            returns.index[0] - pd.Timedelta(days=1)
        ]),
        equity,
    ])

    drawdown = (
        equity_with_start / equity_with_start.cummax()
    ) - 1

    return {
        "Trading Days": len(returns),
        "Total Return": total_return,
        "CAGR": cagr,
        "Annual Volatility": annual_volatility,
        "Sharpe Ratio": sharpe,
        "Maximum Drawdown": float(drawdown.min()),
        "Positive Days": float((returns > 0).mean()),
    }


# ============================================================
# 5. ANNUAL WALK-FORWARD RESULTS
# ============================================================

annual_records = []

for year, group in daily.groupby(daily.index.year):

    strategy_metrics = calculate_metrics(group["Return"])
    spy_metrics = calculate_metrics(group["SPY Return"])

    annual_records.append({
        "Year": year,
        **{
            f"Strategy {key}": value
            for key, value in strategy_metrics.items()
        },
        **{
            f"SPY {key}": value
            for key, value in spy_metrics.items()
        },
        "Strategy Return": float(
            (1 + group["Return"]).prod() - 1
        ),
        "SPY Return": float(
            (1 + group["SPY Return"]).prod() - 1
        ),
        "Return Difference vs SPY": float(
            (1 + group["Return"]).prod()
            - (1 + group["SPY Return"]).prod()
        ),
    })

annual = pd.DataFrame(annual_records)
annual.to_csv(
    RESULTS_DIR / "walk_forward_annual_summary.csv",
    index=False,
)

# Overall test-period metrics.
overall_strategy = calculate_metrics(daily["Return"])
overall_spy = calculate_metrics(daily["SPY Return"])

overall = pd.DataFrame([
    {"Strategy": "Candidate B", **overall_strategy},
    {"Strategy": "SPY", **overall_spy},
])

overall.to_csv(
    RESULTS_DIR / "walk_forward_overall_summary.csv",
    index=False,
)


# ============================================================
# 6. PRINT RESULTS
# ============================================================

pd.set_option("display.max_columns", None)
pd.set_option("display.width", 200)

print("ANNUAL WALK-FORWARD RESULTS")
print(annual.round(4).to_string(index=False))

print("\nOVERALL TEST-PERIOD RESULTS")
print(overall.round(4).to_string(index=False))

print("\nFiles saved:")
print("- results/walk_forward_daily.csv")
print("- results/walk_forward_trades.csv")
print("- results/walk_forward_annual_summary.csv")
print("- results/walk_forward_overall_summary.csv")