from pathlib import Path
import numpy as np
import pandas as pd

from config import TICKERS, BENCHMARK, INITIAL_CAPITAL, TRANSACTION_COST

# ============================================================
# SETTINGS
# ============================================================

DATA_FILE = Path("data/prices.csv")
OUTPUT_DIR = Path("results")
OUTPUT_DIR.mkdir(exist_ok=True)

TEST_START = "2022-01-01"
TEST_END = "2026-01-01"  # Exclusive: includes data through 2025-12-31

# Freeze these configurations before examining test results.
STRATEGIES = {
    "Baseline": {
        "lookback": 252,
        "skip": 21,
        "top_n": 3,
        "frequency": "MONTHLY",
    },
    "Candidate A": {
        "lookback": 252,
        "skip": 5,
        "top_n": 7,
        "frequency": "MONTHLY",
    },
    "Candidate B": {
        "lookback": 504,
        "skip": 5,
        "top_n": 7,
        "frequency": "MONTHLY",
    },
    "Candidate C": {
        "lookback": 252,
        "skip": 21,
        "top_n": 7,
        "frequency": "QUARTERLY",
    },
}


# ============================================================
# 1. LOAD DATA
# ============================================================

def load_prices():
    if not DATA_FILE.exists():
        raise FileNotFoundError(
            "data/prices.csv not found. Run python data_loader.py first."
        )

    prices = pd.read_csv(
        DATA_FILE,
        index_col="Date",
        parse_dates=True,
    ).sort_index()

    required = TICKERS + [BENCHMARK]
    missing = [ticker for ticker in required if ticker not in prices.columns]

    if missing:
        raise ValueError(f"Missing price columns: {missing}")

    prices = prices[required].copy()
    prices = prices.loc[~prices.index.duplicated(keep="last")]
    prices = prices.dropna(subset=[BENCHMARK])

    prices = prices.loc[
        (prices.index < pd.Timestamp(TEST_END))
    ]

    if prices.empty:
        raise ValueError("No price data is available for the requested period.")

    print(f"Historical data begins: {prices.index.min().date()}")
    print(f"Historical data ends:   {prices.index.max().date()}")

    return prices


# ============================================================
# 2. CALCULATE MOMENTUM SIGNALS
# ============================================================

def calculate_signals(prices, lookback, skip, frequency):
    stock_prices = prices[TICKERS]

    # Example: 252-day lookback and 21-day skip.
    # Compares the price 21 trading days ago with the price
    # 252 trading days ago.
    momentum = (
        stock_prices.shift(skip)
        / stock_prices.shift(lookback)
        - 1
    )

    if frequency == "MONTHLY":
        periods = momentum.index.to_period("M")
    elif frequency == "QUARTERLY":
        periods = momentum.index.to_period("Q")
    else:
        raise ValueError(f"Unsupported frequency: {frequency}")

    # Keep the final available trading-day signal of each period.
    signals = momentum.groupby(periods).tail(1)

    return signals


# ============================================================
# 3. CREATE REBALANCING SCHEDULE
# ============================================================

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

        # Signal is observed at the close.
        # Execute on the following trading day.
        execution_date = trading_dates[position + 1]

        # Only trade during the out-of-sample period.
        if execution_date < pd.Timestamp(TEST_START):
            continue

        if execution_date >= pd.Timestamp(TEST_END):
            continue

        eligible = scores.dropna()

        if eligible.empty:
            continue

        selected = eligible.sort_values(
            ascending=False
        ).head(top_n)

        target_weights = pd.Series(
            0.0,
            index=TICKERS,
        )

        target_weights.loc[selected.index] = 1.0 / len(selected)

        schedule[execution_date] = {
            "signal_date": signal_date,
            "weights": target_weights,
            "selected": list(selected.index),
        }

    return schedule


# ============================================================
# 4. RUN THE OUT-OF-SAMPLE BACKTEST
# ============================================================

def run_backtest(prices, schedule):
    if not schedule:
        return None

    stock_returns = (
        prices[TICKERS]
        .pct_change(fill_method=None)
    )

    # Missing returns are temporarily set to zero, but a stock
    # with a missing price on a scheduled execution date cannot
    # be selected for that execution.
    first_execution = min(schedule.keys())

    test_dates = prices.index[
        (prices.index >= first_execution)
        & (prices.index >= pd.Timestamp(TEST_START))
        & (prices.index < pd.Timestamp(TEST_END))
    ]

    weights = pd.Series(0.0, index=TICKERS)
    portfolio_value = INITIAL_CAPITAL

    daily_records = []
    trade_records = []

    for date in test_dates:

        daily_stock_returns = stock_returns.loc[date]

        # Do not silently treat missing prices as real zero returns.
        # If a stock is currently held and has a missing return,
        # stop rather than report potentially misleading results.
        held_stocks = weights[weights > 0].index
        missing_held_returns = daily_stock_returns.loc[
            held_stocks
        ].isna()

        if missing_held_returns.any():
            missing_names = list(
                missing_held_returns[missing_held_returns].index
            )
            raise ValueError(
                f"Missing daily returns for held stocks on "
                f"{date.date()}: {missing_names}. "
                "Inspect the price data before trusting the results."
            )

        daily_stock_returns = daily_stock_returns.fillna(0.0)

        gross_return = float(
            (weights * daily_stock_returns).sum()
        )

        # Let the portfolio weights drift with market performance.
        updated_values = weights * (1 + daily_stock_returns)

        if updated_values.sum() > 0:
            drifted_weights = updated_values / updated_values.sum()
        else:
            drifted_weights = pd.Series(0.0, index=TICKERS)

        turnover = 0.0
        trading_cost = 0.0
        selected_stocks = ""

        if date in schedule:
            target_weights = schedule[date]["weights"]

            # Skip execution if a selected stock has no price.
            selected_names = schedule[date]["selected"]

            missing_selected = prices.loc[
                date, selected_names
            ].isna()

            if missing_selected.any():
                bad_names = list(
                    missing_selected[missing_selected].index
                )
                raise ValueError(
                    f"Missing prices for selected stocks on "
                    f"{date.date()}: {bad_names}. "
                    "Inspect the price data before trusting the results."
                )

            turnover = float(
                (target_weights - drifted_weights).abs().sum()
            )

            trading_cost = turnover * TRANSACTION_COST
            selected_stocks = ", ".join(selected_names)

            trade_records.append({
                "Execution Date": date,
                "Signal Date": schedule[date]["signal_date"],
                "Selected Stocks": selected_stocks,
                "Turnover": turnover,
                "Transaction Cost": trading_cost,
            })

            weights = target_weights.copy()

        else:
            weights = drifted_weights.copy()

        portfolio_value *= (
            (1 + gross_return) * (1 - trading_cost)
        )

        previous_value = (
            daily_records[-1]["Portfolio Value"]
            if daily_records
            else INITIAL_CAPITAL
        )

        net_return = portfolio_value / previous_value - 1

        daily_records.append({
            "Date": date,
            "Return": net_return,
            "Portfolio Value": portfolio_value,
            "Gross Return": gross_return,
            "Turnover": turnover,
            "Transaction Cost": trading_cost,
        })

    daily_results = pd.DataFrame(
        daily_records
    ).set_index("Date")

    trades = pd.DataFrame(trade_records)

    return daily_results, trades


# ============================================================
# 5. CALCULATE PERFORMANCE METRICS
# ============================================================

def calculate_metrics(returns):
    returns = returns.dropna()

    if returns.empty:
        return {}

    equity = INITIAL_CAPITAL * (1 + returns).cumprod()

    ending_value = equity.iloc[-1]
    total_return = ending_value / INITIAL_CAPITAL - 1

    elapsed_days = (
        returns.index[-1] - returns.index[0]
    ).days

    years = elapsed_days / 365.25

    cagr = (
        (ending_value / INITIAL_CAPITAL) ** (1 / years) - 1
        if years > 0
        else np.nan
    )

    volatility = returns.std(ddof=1) * np.sqrt(252)

    sharpe = (
        returns.mean() / returns.std(ddof=1) * np.sqrt(252)
        if len(returns) > 1 and returns.std(ddof=1) > 0
        else np.nan
    )

    equity_with_start = pd.concat([
        pd.Series(
            [INITIAL_CAPITAL],
            index=[returns.index[0] - pd.Timedelta(days=1)],
        ),
        equity,
    ])

    drawdown = (
        equity_with_start / equity_with_start.cummax() - 1
    )

    max_drawdown = drawdown.min()

    return {
        "Ending Value": ending_value,
        "Total Return": total_return,
        "CAGR": cagr,
        "Annual Volatility": volatility,
        "Sharpe Ratio": sharpe,
        "Maximum Drawdown": max_drawdown,
        "Positive Days": (returns > 0).mean(),
    }


# ============================================================
# 6. MAIN PROGRAM
# ============================================================

def main():
    print("=" * 75)
    print("OUT-OF-SAMPLE MOMENTUM STRATEGY TEST")
    print("=" * 75)

    prices = load_prices()

    print(f"\nTest period: {TEST_START} to {TEST_END} (exclusive)")
    print(f"Initial capital: ${INITIAL_CAPITAL:,.2f}")
    print(f"Transaction cost assumption: {TRANSACTION_COST:.2%}")
    print(f"Strategies to test: {len(STRATEGIES)}")

    all_metrics = []
    daily_outputs = []
    trade_outputs = []

    for strategy_name, parameters in STRATEGIES.items():

        print(f"\nTesting: {strategy_name}")

        signals = calculate_signals(
            prices,
            parameters["lookback"],
            parameters["skip"],
            parameters["frequency"],
        )

        schedule = create_schedule(
            signals,
            prices.index,
            parameters["top_n"],
        )

        backtest = run_backtest(prices, schedule)

        if backtest is None:
            print("No valid rebalancing dates. Skipping.")
            continue

        daily_results, trades = backtest

        # Build SPY returns over exactly the same test dates.
        benchmark_returns = (
            prices[BENCHMARK]
            .pct_change(fill_method=None)
            .reindex(daily_results.index)
        )

        if benchmark_returns.isna().any():
            raise ValueError(
                "SPY has missing returns during the test period."
            )

        # Both portfolios begin at the same initial value.
        # Set the first daily return to zero because there is
        # no preceding test-period close-to-close return.
        benchmark_returns.iloc[0] = 0.0

        strategy_metrics = calculate_metrics(
            daily_results["Return"]
        )

        benchmark_metrics = calculate_metrics(
            benchmark_returns
        )

        all_metrics.append({
            "Strategy": strategy_name,
            "Lookback": parameters["lookback"],
            "Skip": parameters["skip"],
            "Top N": parameters["top_n"],
            "Frequency": parameters["frequency"],
            "Rebalances": len(schedule),
            **strategy_metrics,
            "SPY CAGR": benchmark_metrics["CAGR"],
            "CAGR Difference vs SPY": (
                strategy_metrics["CAGR"]
                - benchmark_metrics["CAGR"]
            ),
            "SPY Sharpe": benchmark_metrics["Sharpe Ratio"],
            "SPY Max Drawdown": benchmark_metrics["Maximum Drawdown"],
        })

        strategy_daily = daily_results.copy()
        strategy_daily["Strategy"] = strategy_name
        strategy_daily["SPY Return"] = benchmark_returns
        strategy_daily["SPY Equity"] = (
            INITIAL_CAPITAL * (1 + benchmark_returns).cumprod()
        )

        daily_outputs.append(strategy_daily.reset_index())

        if not trades.empty:
            trades["Strategy"] = strategy_name
            trade_outputs.append(trades)

        print(f"Rebalances: {len(schedule)}")
        print(
            f"Ending value: "
            f"${strategy_metrics['Ending Value']:,.2f}"
        )
        print(f"CAGR: {strategy_metrics['CAGR']:.2%}")
        print(f"Sharpe ratio: {strategy_metrics['Sharpe Ratio']:.3f}")

    if not all_metrics:
        raise RuntimeError("No valid out-of-sample results were generated.")

    summary = pd.DataFrame(all_metrics)

    summary = summary.sort_values(
        "CAGR",
        ascending=False,
    )

    summary.to_csv(
        OUTPUT_DIR / "out_of_sample_summary.csv",
        index=False,
    )

    pd.concat(
        daily_outputs,
        ignore_index=True,
    ).to_csv(
        OUTPUT_DIR / "out_of_sample_daily.csv",
        index=False,
    )

    if trade_outputs:
        pd.concat(
            trade_outputs,
            ignore_index=True,
        ).to_csv(
            OUTPUT_DIR / "out_of_sample_trades.csv",
            index=False,
        )

    display_columns = [
        "Strategy",
        "CAGR",
        "SPY CAGR",
        "CAGR Difference vs SPY",
        "Sharpe Ratio",
        "Maximum Drawdown",
        "SPY Max Drawdown",
        "Ending Value",
    ]

    print("\n" + "=" * 100)
    print("OUT-OF-SAMPLE PERFORMANCE SUMMARY")
    print("=" * 100)

    print(
        summary[display_columns].to_string(
            index=False,
            formatters={
                "CAGR": "{:.2%}".format,
                "SPY CAGR": "{:.2%}".format,
                "CAGR Difference vs SPY": "{:+.2%}".format,
                "Sharpe Ratio": "{:.3f}".format,
                "Maximum Drawdown": "{:.2%}".format,
                "SPY Max Drawdown": "{:.2%}".format,
                "Ending Value": "${:,.2f}".format,
            },
        )
    )

    print("\nFiles saved in the results folder:")
    print("- out_of_sample_summary.csv")
    print("- out_of_sample_daily.csv")
    print("- out_of_sample_trades.csv")

    print("\nOut-of-sample testing completed.")


if __name__ == "__main__":
    main()