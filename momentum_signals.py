# momentum_signals.py
#
# Calculate 12-month momentum, skipping the most recent month.
# Rank eligible stocks and display the top 3 at each month-end.

import pandas as pd

from config import (
    TICKERS,
    BENCHMARK,
    LOOKBACK_DAYS,
    SKIP_RECENT_DAYS,
    TOP_N,
)


def main():
    # Load the historical prices downloaded earlier.
    prices = pd.read_csv(
        "data/prices.csv",
        index_col="Date",
        parse_dates=True,
    )

    prices = prices.sort_index()

    print("=" * 65)
    print("EQUITY MOMENTUM SIGNAL GENERATOR")
    print("=" * 65)

    print(f"\nStocks in research universe: {len(TICKERS)}")
    print(f"Lookback period: {LOOKBACK_DAYS} trading days")
    print(f"Recent period skipped: {SKIP_RECENT_DAYS} trading days")
    print(f"Target portfolio size: {TOP_N} stocks")

    # Calculate momentum using historical prices only.
    #
    # Example:
    # Compare the price 21 trading days ago with the price
    # 252 trading days ago.
    #
    # This skips the most recent 21 trading days to reduce
    # the influence of very short-term price movements.

    momentum = (
        prices[TICKERS].shift(SKIP_RECENT_DAYS)
        / prices[TICKERS].shift(LOOKBACK_DAYS)
        - 1
    )

    # Identify the final available trading observation
    # in each calendar month.
    month_end_momentum = momentum.groupby(
        momentum.index.to_period("M")
    ).tail(1)

    # Remove months where the strategy has insufficient
    # historical data to calculate momentum.
    month_end_momentum = month_end_momentum.dropna(
        how="all"
    )

    print("\n" + "=" * 65)
    print("MONTH-END MOMENTUM RANKINGS")
    print("=" * 65)

    for date, scores in month_end_momentum.iterrows():

        # Only rank stocks with a valid momentum score.
        eligible = scores.dropna()

        # Sort from highest momentum to lowest.
        ranking = eligible.sort_values(ascending=False)

        # Select the top N eligible stocks.
        selected = ranking.head(TOP_N)

        print(f"\nMonth-end: {date.strftime('%Y-%m-%d')}")

        if selected.empty:
            print("No eligible stocks.")
            continue

        print("Selected portfolio:")

        for rank, (ticker, score) in enumerate(
            selected.items(),
            start=1,
        ):
            print(
                f"{rank}. {ticker}: "
                f"{score:.2%} momentum"
            )

        print(f"Eligible stocks: {len(eligible)}")

    print("\n" + "=" * 65)
    print("SIGNAL GENERATION COMPLETE")
    print("=" * 65)


if __name__ == "__main__":
    main()