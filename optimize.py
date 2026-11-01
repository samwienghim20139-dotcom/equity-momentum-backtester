
from pathlib import Path
import itertools
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from config import (
    TICKERS,
    DIVERSIFICATION_ASSETS,
    BENCHMARK,
    INITIAL_CAPITAL,
    TRANSACTION_COST,
    PORTFOLIO_ALLOCATION_PRESETS,
    DEFAULT_ALLOCATION,
)

DATA_FILE = Path("data/prices.csv")
OUTPUT_DIR = Path("results")
OUTPUT_DIR.mkdir(exist_ok=True)
PORTFOLIO_ASSETS = TICKERS + DIVERSIFICATION_ASSETS

# Parameter combinations to test
LOOKBACK_OPTIONS = [126, 252, 504]
SKIP_OPTIONS = [0, 5, 21]
TOP_N_OPTIONS = [3, 5, 7]
FREQUENCIES = ["MONTHLY", "QUARTERLY"]
BUY_AND_HOLD_OPTIONS = [False, True]
ALLOCATION_OPTIONS = list(PORTFOLIO_ALLOCATION_PRESETS.keys())


def get_target_weights(selected, allocation_name=DEFAULT_ALLOCATION):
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
        for ticker in selected:
            if ticker in weights.index:
                weights[ticker] = equity_weight / len(selected)

    if allocation["gold"] > 0 and "GLD" in weights.index:
        weights["GLD"] = allocation["gold"]

    if allocation["bond"] > 0 and "EDV" in weights.index:
        weights["EDV"] = allocation["bond"]

    total = weights.sum()
    if total > 0:
        weights = weights / total

    return weights


def load_prices():
    if not DATA_FILE.exists():
        raise FileNotFoundError(
            "data/prices.csv not found. Run python data_loader.py first."
        )

    prices = pd.read_csv(
        DATA_FILE, index_col="Date", parse_dates=True
    ).sort_index()

    required = TICKERS + DIVERSIFICATION_ASSETS + [BENCHMARK]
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


def create_schedule(
    signals,
    trading_dates,
    top_n,
    buy_and_hold=False,
    allocation_name=DEFAULT_ALLOCATION,
):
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

        target_weights = get_target_weights(
            selected.index,
            allocation_name=allocation_name,
        )

        schedule[execution_date] = {
            "weights": target_weights,
            "selected": list(selected.index),
        }

        if buy_and_hold:
            break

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

    asset_returns = (
        prices[PORTFOLIO_ASSETS]
        .pct_change(fill_method=None)
        .fillna(0.0)
    )

    first_execution = min(schedule.keys())

    dates = prices.index[
        prices.index >= first_execution
    ]

    weights = pd.Series(0.0, index=PORTFOLIO_ASSETS)
    portfolio_value = INITIAL_CAPITAL

    daily_returns = []
    turnover_records = []

    for date in dates:

        daily_asset_returns = asset_returns.loc[date]

        gross_return = float(
            (weights * daily_asset_returns).sum()
        )

        updated_values = (
            weights * (1 + daily_asset_returns)
        )

        if updated_values.sum() > 0:
            drifted_weights = (
                updated_values / updated_values.sum()
            )
        else:
            drifted_weights = pd.Series(0.0, index=PORTFOLIO_ASSETS)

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


def select_top_candidates(results, n=5):
    candidates = results.copy()

    if candidates.empty:
        return candidates

    numeric_cols = [
        "CAGR",
        "Sharpe Ratio",
        "Annual Volatility",
        "Maximum Drawdown",
    ]

    for col in numeric_cols:
        if col not in candidates.columns:
            continue
        candidates[col] = pd.to_numeric(candidates[col], errors="coerce")

    def normalize(series):
        if series.dropna().empty:
            return pd.Series(0.0, index=series.index)

        series = series.astype(float)
        min_v = series.min()
        max_v = series.max()
        if pd.isna(min_v) or pd.isna(max_v) or max_v == min_v:
            return pd.Series(0.5, index=series.index)
        return (series - min_v) / (max_v - min_v)

    candidates["CAGR_score"] = normalize(candidates["CAGR"])
    candidates["Sharpe_score"] = normalize(candidates["Sharpe Ratio"])
    vol_norm = normalize(candidates["Annual Volatility"])
    drawdown_norm = normalize(abs(candidates["Maximum Drawdown"]))
    candidates["Volatility_score"] = 1.0 - vol_norm
    candidates["Drawdown_score"] = 1.0 - drawdown_norm

    candidates["Composite Score"] = (
        0.45 * candidates["CAGR_score"]
        + 0.35 * candidates["Sharpe_score"]
        + 0.10 * candidates["Volatility_score"]
        + 0.10 * candidates["Drawdown_score"]
    )

    return candidates.sort_values(
        "Composite Score",
        ascending=False,
    ).head(n).reset_index(drop=True)


def build_top5_vs_spy_chart(prices, results, output_path):
    top_candidates = select_top_candidates(results, n=5)

    if top_candidates.empty:
        return top_candidates

    benchmark_returns = prices[BENCHMARK].pct_change(fill_method=None).fillna(0.0)
    benchmark_equity = INITIAL_CAPITAL * (1 + benchmark_returns).cumprod()

    fig, ax = plt.subplots(figsize=(14, 8))

    ax.plot(
        benchmark_equity.index,
        benchmark_equity,
        label="SPY",
        linewidth=2.2,
        color="black",
    )

    for idx, row in top_candidates.iterrows():
        lookback = int(row["Lookback"])
        skip = int(row["Skip"])
        top_n = int(row["Top N"])
        frequency = row["Frequency"]
        buy_and_hold = bool(row["Buy and Hold"])
        allocation_name = row["Allocation"]

        signals = calculate_signals(prices, lookback, skip, frequency)
        schedule = create_schedule(
            signals,
            prices.index,
            top_n,
            buy_and_hold=buy_and_hold,
            allocation_name=allocation_name,
        )

        backtest = run_backtest(prices, schedule)
        if backtest is None:
            continue

        daily_results, _ = backtest
        equity = INITIAL_CAPITAL * (1 + daily_results["Return"]).cumprod()
        label = (
            f"{lookback}/{skip}/{top_n}/{frequency}"
            f"|{'BH' if buy_and_hold else 'Rebal'}|{allocation_name}"
        )
        ax.plot(daily_results.index, equity, label=label, alpha=0.9)

    ax.set_title("Top 5 Candidate Strategies vs SPY")
    ax.set_xlabel("Date")
    ax.set_ylabel("Portfolio Value")
    ax.legend(loc="best", fontsize=8)
    ax.grid(True, alpha=0.25)
    fig.tight_layout()
    fig.savefig(output_path, dpi=200)
    plt.close(fig)

    return top_candidates


def main():
    print("=" * 70)
    print("MOMENTUM STRATEGY OPTIMISATION")
    print("=" * 70)

    prices = load_prices()

    print(f"\nPrice observations: {len(prices)}")
    total_combinations = (
        len(LOOKBACK_OPTIONS)
        * len(SKIP_OPTIONS)
        * len(TOP_N_OPTIONS)
        * len(FREQUENCIES)
        * len(BUY_AND_HOLD_OPTIONS)
        * len(ALLOCATION_OPTIONS)
    )
    print(f"Testing {total_combinations} combinations...")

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
        BUY_AND_HOLD_OPTIONS,
        ALLOCATION_OPTIONS,
    )

    for lookback, skip, top_n, frequency, buy_and_hold, allocation_name in combinations:

        signals = calculate_signals(
            prices, lookback, skip, frequency
        )

        schedule = create_schedule(
            signals,
            prices.index,
            top_n,
            buy_and_hold=buy_and_hold,
            allocation_name=allocation_name,
        )

        backtest = run_backtest(prices, schedule)

        if backtest is None:
            continue

        daily_results, trades = backtest

        strategy_returns = daily_results["Return"]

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
            "Buy and Hold": buy_and_hold,
            "Allocation": allocation_name,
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

    top_candidates = select_top_candidates(results, n=5)
    top_candidates.to_csv(
        OUTPUT_DIR / "top5_candidates_summary.csv",
        index=False,
    )

    best_candidate = top_candidates.iloc[0]
    best_config = {
        "lookback": int(best_candidate["Lookback"]),
        "skip": int(best_candidate["Skip"]),
        "top_n": int(best_candidate["Top N"]),
        "frequency": best_candidate["Frequency"],
        "buy_and_hold": bool(best_candidate["Buy and Hold"]),
        "allocation_name": best_candidate["Allocation"],
    }

    best_signals = calculate_signals(
        prices,
        best_config["lookback"],
        best_config["skip"],
        best_config["frequency"],
    )
    best_schedule = create_schedule(
        best_signals,
        prices.index,
        best_config["top_n"],
        buy_and_hold=best_config["buy_and_hold"],
        allocation_name=best_config["allocation_name"],
    )
    best_backtest = run_backtest(prices, best_schedule)
    if best_backtest is not None:
        best_daily, best_trades = best_backtest
        best_daily.to_csv(
            OUTPUT_DIR / "best_candidate_daily.csv",
            index=True,
        )
        if not best_trades.empty:
            best_trades.to_csv(
                OUTPUT_DIR / "best_candidate_trades.csv",
                index=False,
            )

    graph_path = OUTPUT_DIR / "top5_candidates_vs_spy.png"
    build_top5_vs_spy_chart(prices, results, graph_path)

    baseline = results[
        (results["Lookback"] == 252) &
        (results["Skip"] == 21) &
        (results["Top N"] == 3) &
        (results["Frequency"] == "MONTHLY") &
        (results["Buy and Hold"] == False) &
        (results["Allocation"] == DEFAULT_ALLOCATION)
    ]

    print("\n" + "=" * 70)
    print("TOP 5 STRATEGY CONFIGURATIONS")
    print("=" * 70)

    columns = [
        "Lookback",
        "Skip",
        "Top N",
        "Frequency",
        "Buy and Hold",
        "Allocation",
        "CAGR",
        "Sharpe Ratio",
        "Annual Volatility",
        "Maximum Drawdown",
        "Composite Score",
    ]

    top5_display = top_candidates[columns].head(5).copy()
    for col in ["CAGR", "Sharpe Ratio", "Annual Volatility", "Maximum Drawdown"]:
        top5_display[col] = top5_display[col].map(
            lambda x: f"{float(x):.2%}" if pd.notna(x) else ""
        )
    top5_display["Composite Score"] = top5_display["Composite Score"].map(
        lambda x: f"{float(x):.3f}" if pd.notna(x) else ""
    )
    print(top5_display.to_string(index=False))

    print("\n" + "=" * 70)
    print("BEST PERFORMANCE CANDIDATE")
    print("=" * 70)
    print(best_config)
    print(f"Composite Score: {best_candidate['Composite Score']:.4f}")

    print("\n" + "=" * 70)
    print("ORIGINAL BASELINE STRATEGY")
    print("=" * 70)

    if not baseline.empty:
        baseline_display = baseline[columns[:10]].copy()
        for col in ["CAGR", "Sharpe Ratio", "Annual Volatility", "Maximum Drawdown"]:
            baseline_display[col] = baseline_display[col].map(
                lambda x: f"{float(x):.2%}" if pd.notna(x) else ""
            )
        print(baseline_display.to_string(index=False))

    print("\n" + "=" * 70)
    print("OPTIMISATION COMPLETED")
    print("=" * 70)

    print(f"\nTotal combinations tested: {len(results)}")
    print(f"Results saved to: {output_file}")
    print(f"Top 5 summary saved to: {OUTPUT_DIR / 'top5_candidates_summary.csv'}")
    print(f"Top 5 chart saved to: {graph_path}")


if __name__ == "__main__":
    main()
