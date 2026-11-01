
# backtest.py
#
# Monthly equity momentum backtester.
# Signals are calculated at month-end.
# Trades are executed at the next trading day's close.

from pathlib import Path

import numpy as np
import pandas as pd

from config import (
    TICKERS,
    DIVERSIFICATION_ASSETS,
    BENCHMARK,
    LOOKBACK_DAYS,
    SKIP_RECENT_DAYS,
    TOP_N,
    INITIAL_CAPITAL,
    TRANSACTION_COST,
    PORTFOLIO_ALLOCATION_PRESETS,
    DEFAULT_ALLOCATION,
    BUY_AND_HOLD,
)


DATA_FILE = Path("data/prices.csv")
OUTPUT_DIR = Path("results")
OUTPUT_DIR.mkdir(exist_ok=True)
PORTFOLIO_ASSETS = TICKERS + DIVERSIFICATION_ASSETS


def get_target_weights(selected, allocation_name=DEFAULT_ALLOCATION):
    """Build a target portfolio weight vector for the selected names."""

    allocation = PORTFOLIO_ALLOCATION_PRESETS.get(
        allocation_name,
        PORTFOLIO_ALLOCATION_PRESETS[DEFAULT_ALLOCATION],
    )

    weights = pd.Series(0.0, index=PORTFOLIO_ASSETS)

    selected = list(selected)
    if not selected:
        return weights

    equity_weight = allocation["equity"]
    if equity_weight > 0:
        equity_alloc = equity_weight / len(selected)
        for ticker in selected:
            if ticker in weights.index:
                weights[ticker] = equity_alloc

    if allocation["gold"] > 0 and "GLD" in weights.index:
        weights["GLD"] = allocation["gold"]

    if allocation["bond"] > 0 and "EDV" in weights.index:
        weights["EDV"] = allocation["bond"]

    total = weights.sum()
    if total > 0:
        weights = weights / total

    return weights


def load_prices():
    """Load and prepare historical adjusted prices."""

    if not DATA_FILE.exists():
        raise FileNotFoundError(
            "data/prices.csv not found. Run data_loader.py first."
        )

    prices = pd.read_csv(
        DATA_FILE,
        index_col="Date",
        parse_dates=True,
    ).sort_index()

    required = TICKERS + DIVERSIFICATION_ASSETS + [BENCHMARK]
    missing = [ticker for ticker in required if ticker not in prices.columns]

    if missing:
        raise ValueError(f"Missing price columns: {missing}")

    prices = prices[required].copy()

    # Remove dates where the benchmark has no price.
    prices = prices.dropna(subset=[BENCHMARK])

    return prices


def calculate_signals(prices):
    """
    Calculate momentum:
    Price 21 trading days ago / price 252 trading days ago - 1.

    The most recent 21 trading days are skipped.
    """

    stock_prices = prices[TICKERS]

    momentum = (
        stock_prices.shift(SKIP_RECENT_DAYS)
        / stock_prices.shift(LOOKBACK_DAYS)
        - 1
    )

    # Take the final available observation in each month.
    month_end_signals = momentum.groupby(
        momentum.index.to_period("M")
    ).tail(1)

    return month_end_signals


def create_rebalance_schedule(
    signals,
    trading_dates,
    allocation_name=DEFAULT_ALLOCATION,
    buy_and_hold=BUY_AND_HOLD,
):
    """
    Select the top N stocks at month-end.

    Execute each signal on the next available trading date. If buy-and-hold
    is enabled, only the first valid signal is used and the portfolio is then
    held without further rebalancing.
    """

    schedule = {}

    date_positions = {
        date: position
        for position, date in enumerate(trading_dates)
    }

    for signal_date, scores in signals.iterrows():

        if signal_date not in date_positions:
            continue

        position = date_positions[signal_date]

        if position + 1 >= len(trading_dates):
            continue

        execution_date = trading_dates[position + 1]

        eligible = scores.dropna()

        selected = eligible.sort_values(
            ascending=False
        ).head(TOP_N)

        if selected.empty:
            continue

        target_weights = get_target_weights(
            selected.index,
            allocation_name=allocation_name,
        )

        schedule[execution_date] = {
            "signal_date": signal_date,
            "weights": target_weights,
            "selected": list(selected.index),
        }

        if buy_and_hold:
            break

    return schedule


def run_backtest(prices, schedule):
    """
    Simulate daily portfolio returns.

    Existing holdings earn the return up to the execution
    day's close. New target weights take effect after that
    close, so they begin earning returns the following day.

    Transaction costs are deducted when trades are executed.
    """

    asset_returns = (
        prices[PORTFOLIO_ASSETS]
        .pct_change(fill_method=None)
        .fillna(0.0)
    )

    benchmark_returns = (
        prices[BENCHMARK]
        .pct_change(fill_method=None)
        .fillna(0.0)
    )

    first_execution = min(schedule.keys())

    dates = prices.index[prices.index >= first_execution]

    weights = pd.Series(0.0, index=PORTFOLIO_ASSETS)

    portfolio_value = INITIAL_CAPITAL

    results = []
    trade_records = []

    for date in dates:

        daily_asset_returns = asset_returns.loc[date]

        gross_return = float(
            (weights * daily_asset_returns).sum()
        )

        growth_factors = 1.0 + daily_asset_returns
        updated_values = weights * growth_factors

        if updated_values.sum() > 0:
            drifted_weights = updated_values / updated_values.sum()
        else:
            drifted_weights = pd.Series(0.0, index=PORTFOLIO_ASSETS)

        turnover = 0.0
        trading_cost = 0.0

        if date in schedule:

            target_weights = schedule[date]["weights"]

            turnover = float(
                (target_weights - drifted_weights).abs().sum()
            )

            trading_cost = turnover * TRANSACTION_COST

            trade_records.append({
                "execution_date": date,
                "signal_date": schedule[date]["signal_date"],
                "selected_stocks": ", ".join(
                    schedule[date]["selected"]
                ),
                "turnover": turnover,
                "transaction_cost": trading_cost,
            })

            weights = target_weights.copy()

        else:
            weights = drifted_weights.copy()

        portfolio_value *= (
            (1.0 + gross_return)
            * (1.0 - trading_cost)
        )

        net_return = (
            portfolio_value
            / (
                results[-1]["portfolio_value"]
                if results
                else INITIAL_CAPITAL
            )
            - 1.0
        )

        benchmark_daily_return = (
            0.0
            if date == first_execution
            else float(benchmark_returns.loc[date])
        )

        results.append({
            "date": date,
            "gross_return": gross_return,
            "net_return": net_return,
            "benchmark_return": benchmark_daily_return,
            "portfolio_value": portfolio_value,
            "turnover": turnover,
            "transaction_cost": trading_cost,
        })

    daily_results = pd.DataFrame(results).set_index("date")

    trades = pd.DataFrame(trade_records)

    return daily_results, trades


def calculate_metrics(returns, starting_capital):
    """Calculate common investment performance statistics."""

    returns = returns.dropna()

    if len(returns) == 0:
        return {}

    ending_value = starting_capital * (1 + returns).prod()

    total_return = ending_value / starting_capital - 1

    years = len(returns) / 252

    cagr = (
        (ending_value / starting_capital) ** (1 / years) - 1
        if years > 0
        else np.nan
    )

    annual_volatility = returns.std() * np.sqrt(252)

    sharpe_ratio = (
        returns.mean() / returns.std() * np.sqrt(252)
        if returns.std() != 0
        else np.nan
    )

    equity_curve = (1 + returns).cumprod()

    running_peak = equity_curve.cummax()

    drawdown = equity_curve / running_peak - 1

    maximum_drawdown = drawdown.min()

    win_rate = (returns > 0).mean()

    return {
        "Ending Value": ending_value,
        "Total Return": total_return,
        "CAGR": cagr,
        "Annual Volatility": annual_volatility,
        "Sharpe Ratio": sharpe_ratio,
        "Maximum Drawdown": maximum_drawdown,
        "Daily Win Rate": win_rate,
    }


def main():

    print("=" * 65)
    print("EQUITY MOMENTUM BACKTESTER")
    print("=" * 65)

    prices = load_prices()

    print(f"\nPrice observations: {len(prices)}")
    print(f"First date: {prices.index.min().date()}")
    print(f"Last date: {prices.index.max().date()}")

    # Generate momentum signals.
    signals = calculate_signals(prices)

    # Create next-trading-day execution schedule.
    schedule = create_rebalance_schedule(
        signals,
        prices.index,
    )

    if not schedule:
        raise RuntimeError(
            "No rebalance dates were generated. "
            "Check the price history and momentum settings."
        )

    print(f"\nNumber of rebalances: {len(schedule)}")

    # Run the simulation.
    daily_results, trades = run_backtest(
        prices,
        schedule,
    )

    # Calculate portfolio and benchmark performance.
    portfolio_metrics = calculate_metrics(
        daily_results["net_return"],
        INITIAL_CAPITAL,
    )

    benchmark_metrics = calculate_metrics(
        daily_results["benchmark_return"],
        INITIAL_CAPITAL,
    )

    summary = pd.DataFrame({
        "Momentum Strategy": portfolio_metrics,
        "SPY Benchmark": benchmark_metrics,
    })

    # Save results.
    daily_results.to_csv(
        OUTPUT_DIR / "daily_results.csv"
    )

    trades.to_csv(
        OUTPUT_DIR / "trades.csv",
        index=False,
    )

    summary.to_csv(
        OUTPUT_DIR / "performance_summary.csv"
    )

    print("\n" + "=" * 65)
    print("BACKTEST PERFORMANCE")
    print("=" * 65)

    print(summary.to_string(float_format=lambda x: f"{x:,.4f}"))

    print("\n" + "=" * 65)
    print("LATEST PORTFOLIO VALUE")
    print("=" * 65)

    print(
        f"Momentum Strategy: "
        f"${daily_results['portfolio_value'].iloc[-1]:,.2f}"
    )

    print("\nFiles saved in the results folder:")
    print("- daily_results.csv")
    print("- trades.csv")
    print("- performance_summary.csv")

    print("\nBacktest completed successfully.")


if __name__ == "__main__":
    main()
