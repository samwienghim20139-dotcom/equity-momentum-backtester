
from pathlib import Path
import itertools
import numpy as np
import pandas as pd

from config import (
    TICKERS,
    BENCHMARK,
    INITIAL_CAPITAL,
    TRANSACTION_COST,
)

DATA_FILE = Path("data/prices.csv")
OUTPUT_DIR = Path("results")
OUTPUT_DIR.mkdir(exist_ok=True)

# Parameter combinations to test
LOOKBACK_OPTIONS = [126, 252, 504]
SKIP_OPTIONS = [0, 5, 21]
TOP_N_OPTIONS = [3, 5, 7]
FREQUENCIES = ["MONTHLY", "QUARTERLY"]


def load_prices():
    if not DATA_FILE.exists():
        raise FileNotFoundError(
            "data/prices.csv not found. Run python data_loader.py first."
        )

    prices = pd.read_csv(
        DATA_FILE, index_col="Date", parse_dates=True
    ).sort_index()

    required = TICKERS + [BENCHMARK]
    missing = [ticker for ticker in required if ticker not in prices.columns]

    if missing:
        raise ValueError(f"Missing price columns: {missing}")

    prices = prices[required].copy()
    prices = prices.dropna(subset=[BENCHMARK])

    return prices


def calculate_signals(prices, lookback, skip, frequency):
    stock_prices = prices[TICKERS]

    momentum = (
        stock_prices.shift(skip) /
        stock_prices.shift(lookback)
        - 1
    )

    if frequency == "MONTHLY":
        period = momentum.index.to_period("M")
    else:
        period = momentum.index.to_period("Q")

    signals = momentum.groupby(period).tail(1)

    return signals


def create_schedule(signals, trading_dates, top_n):
    schedule = {}

    date_positions = {
        date: position
        for position, date in enumerate(trading_dates)
    }

    for signal_date, scores in signals.iterrows():

        position = date_positions.get(signal_date)

        if position is None or position + 1 >= len(trading_dates):
            continue

        execution_date = trading_dates[position + 1]

        eligible = scores.dropna()
        selected = eligible.sort_values(
            ascending=False
        ).head(top_n)

        if selected.empty:
            continue

        target_weights = pd.Series(
            0.0, index=TICKERS
        )

        target_weights.loc[selected.index] = (
            1.0 / len(selected)
        )

        schedule[execution_date] = {
            "weights": target_weights,
            "selected": list(selected.index),
        }

    return schedule


def calculate_metrics(returns):
    returns = returns.dropna()

    if len(returns) == 0:
        return None

    equity = INITIAL_CAPITAL * (1 + returns).cumprod()

    total_return = equity.iloc[-1] / INITIAL_CAPITAL - 1

    years = (
        (returns.index[-1] - returns.index[0]).days / 365.25
    )

    cagr = (
        (equity.iloc[-1] / INITIAL_CAPITAL) ** (1 / years) - 1
        if years > 0 else np.nan
    )

    volatility = returns.std() * np.sqrt(252)

    sharpe = (
        returns.mean() / returns.std() * np.sqrt(252)
        if returns.std() != 0 else np.nan
    )

    equity_with_start = pd.concat([
        pd.Series(
            [INITIAL_CAPITAL],
            index=[returns.index[0] - pd.Timedelta(days=1)]
        ),
        equity,
    ])

    drawdown = (
        equity_with_start /
        equity_with_start.cummax() - 1
    )

    max_drawdown = drawdown.min()

    return {
        "Total Return": total_return,
        "CAGR": cagr,
        "Annual Volatility": volatility,
        "Sharpe Ratio": sharpe,
        "Maximum Drawdown": max_drawdown,
    }


def run_backtest(prices, schedule):
    if not schedule:
        return None

    stock_returns = (
        prices[TICKERS]
        .pct_change(fill_method=None)
        .fillna(0.0)
    )

    first_execution = min(schedule.keys())

    dates = prices.index[
        prices.index >= first_execution
    ]

    weights = pd.Series(0.0, index=TICKERS)
    portfolio_value = INITIAL_CAPITAL

    daily_returns = []
    turnover_records = []

    for date in dates:

        daily_stock_returns = stock_returns.loc[date]

        gross_return = float(
            (weights * daily_stock_returns).sum()
        )

        # Update portfolio weights after daily price movements
        updated_values = (
            weights * (1 + daily_stock_returns)
        )

        if updated_values.sum() > 0:
            drifted_weights = (
                updated_values / updated_values.sum()
            )
        else:
            drifted_weights = pd.Series(0.0, index=TICKERS)

        trading_cost = 0.0

        if date in schedule:

            target_weights = schedule[date]["weights"]

            turnover = float(
                (target_weights - drifted_weights).abs().sum()
            )

            trading_cost = turnover * TRANSACTION_COST

            turnover_records.append({
                "Date": date,
                "Turnover": turnover,
                "Trading Cost": trading_cost,
            })

            weights = target_weights.copy()

        else:
            weights = drifted_weights.copy()

        portfolio_value *= (
            (1 + gross_return) * (1 - trading_cost)
        )

        daily_returns.append({
            "Date": date,
            "Return": (
                portfolio_value /
                (daily_returns[-1]["Portfolio Value"]
                 if daily_returns else INITIAL_CAPITAL)
                - 1
            ),
            "Portfolio Value": portfolio_value,
        })

    results = pd.DataFrame(daily_returns).set_index("Date")

    trades = pd.DataFrame(turnover_records)

    return results, trades


def main():
    print("=" * 70)
    print("MOMENTUM STRATEGY OPTIMISATION")
    print("=" * 70)

    prices = load_prices()

    print(f"\nPrice observations: {len(prices)}")
    print(f"Testing {len(LOOKBACK_OPTIONS) * len(SKIP_OPTIONS) * len(TOP_N_OPTIONS) * len(FREQUENCIES)} combinations...")

    all_results = []

    benchmark_returns = (
        prices[BENCHMARK]
        .pct_change(fill_method=None)
        .fillna(0.0)
    )

    combinations = itertools.product(
        LOOKBACK_OPTIONS,
        SKIP_OPTIONS,
        TOP_N_OPTIONS,
        FREQUENCIES,
    )

    for lookback, skip, top_n, frequency in combinations:

        signals = calculate_signals(
            prices, lookback, skip, frequency
        )

        schedule = create_schedule(
            signals, prices.index, top_n
        )

        backtest = run_backtest(prices, schedule)

        if backtest is None:
            continue

        daily_results, trades = backtest

        strategy_returns = daily_results["Return"]

        # Align benchmark to the same test dates.
        aligned_benchmark = benchmark_returns.reindex(
            strategy_returns.index
        ).fillna(0.0).copy()

        if len(aligned_benchmark) > 0:
            aligned_benchmark.iloc[0] = 0.0

        metrics = calculate_metrics(strategy_returns)

        if metrics is None:
            continue

        benchmark_metrics = calculate_metrics(
            aligned_benchmark
        )

        all_results.append({
            "Lookback": lookback,
            "Skip": skip,
            "Top N": top_n,
            "Frequency": frequency,
            "Rebalances": len(schedule),
            "Total Trading Cost": (
                trades["Trading Cost"].sum()
                if not trades.empty else 0.0
            ),
            **metrics,
            "SPY CAGR": benchmark_metrics["CAGR"],
            "CAGR Difference vs SPY": (
                metrics["CAGR"] - benchmark_metrics["CAGR"]
            ),
        })

    results = pd.DataFrame(all_results)

    if results.empty:
        raise RuntimeError(
            "No optimisation results generated. Check your data."
        )

    results = results.sort_values(
        "Sharpe Ratio", ascending=False
    ).reset_index(drop=True)

    output_file = OUTPUT_DIR / "optimization_results.csv"
    results.to_csv(output_file, index=False)

    # Find your original baseline configuration
    baseline = results[
        (results["Lookback"] == 252) &
        (results["Skip"] == 21) &
        (results["Top N"] == 3) &
        (results["Frequency"] == "MONTHLY")
    ]

    print("\n" + "=" * 70)
    print("TOP 10 STRATEGY CONFIGURATIONS")
    print("=" * 70)

    columns = [
        "Lookback",
        "Skip",
        "Top N",
        "Frequency",
        "CAGR",
        "Sharpe Ratio",
        "Maximum Drawdown",
        "CAGR Difference vs SPY",
    ]

    print(
        results[columns].head(10).to_string(
            index=False,
            float_format=lambda x: f"{x:.2%}"
        )
    )

    print("\n" + "=" * 70)
    print("ORIGINAL BASELINE STRATEGY")
    print("=" * 70)

    if not baseline.empty:
        print(
            baseline[columns].to_string(
                index=False,
                float_format=lambda x: f"{x:.2%}"
            )
        )

    print("\n" + "=" * 70)
    print("OPTIMISATION COMPLETED")
    print("=" * 70)

    print(f"\nTotal combinations tested: {len(results)}")
    print(f"Results saved to: {output_file}")


if __name__ == "__main__":
    main()
