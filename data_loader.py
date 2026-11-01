# data_loader.py
#
# Download and validate historical stock prices
# for the Equity Momentum Backtester.

from pathlib import Path

import pandas as pd
import yfinance as yf

from config import (
    TICKERS,
    DIVERSIFICATION_ASSETS,
    BENCHMARK,
    START_DATE,
    END_DATE,
)


# Create a folder to store historical data.
DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)


def download_prices():
    """Download adjusted daily closing prices."""

    tickers = TICKERS + DIVERSIFICATION_ASSETS + [BENCHMARK]

    print("=" * 60)
    print("EQUITY MOMENTUM BACKTESTER")
    print("=" * 60)

    print(f"Start date: {START_DATE}")
    print(f"End date (exclusive): {END_DATE}")
    print(f"Number of securities: {len(tickers)}")

    print("\nDownloading historical prices...")

    raw_data = yf.download(
        tickers=tickers,
        start=START_DATE,
        end=END_DATE,
        interval="1d",
        auto_adjust=True,
        group_by="column",
        progress=False,
        threads=True,
    )

    if raw_data.empty:
        raise RuntimeError(
            "No price data was returned. "
            "Check your internet connection and ticker symbols."
        )

    # Extract the closing prices from the downloaded data.
    if isinstance(raw_data.columns, pd.MultiIndex):
        if "Close" not in raw_data.columns.get_level_values(0):
            raise RuntimeError(
                "The downloaded data does not contain closing prices."
            )

        prices = raw_data["Close"].copy()

    else:
        if "Close" not in raw_data.columns:
            raise RuntimeError(
                "The downloaded data does not contain closing prices."
            )

        prices = raw_data[["Close"]].copy()
        prices.columns = [tickers[0]]

    # Standardize column names.
    prices.columns = [
        str(column).upper()
        for column in prices.columns
    ]

    # Ensure dates are sorted and duplicated dates are removed.
    prices = prices.sort_index()
    prices = prices.loc[~prices.index.duplicated(keep="last")]

    # Save the original downloaded price history.
    output_file = DATA_DIR / "prices.csv"
    prices.to_csv(output_file, index_label="Date")

    print(f"\nSaved historical prices to: {output_file}")

    return prices


def validate_prices(prices):
    """Report missing observations and available data."""

    print("\n" + "=" * 60)
    print("DATA QUALITY REPORT")
    print("=" * 60)

    print(f"\nDataset shape: {prices.shape}")
    print(f"First available date: {prices.index.min().date()}")
    print(f"Last available date: {prices.index.max().date()}")

    print("\nAvailable observations by security:")

    for ticker in prices.columns:
        series = prices[ticker].dropna()

        if series.empty:
            print(f"{ticker}: NO DATA")
            continue

        first_date = series.index.min().date()
        last_date = series.index.max().date()

        print(
            f"{ticker}: "
            f"{len(series)} observations | "
            f"{first_date} to {last_date}"
        )

    print("\nMissing observations:")

    missing = prices.isna().sum()

    print(missing.to_string())

    print("\nNon-positive prices:")

    invalid = (prices <= 0).sum()

    print(invalid.to_string())

    # Check that every requested ticker was returned.
    expected = set(TICKERS + DIVERSIFICATION_ASSETS + [BENCHMARK])
    received = set(prices.columns)

    missing_tickers = sorted(expected - received)

    if missing_tickers:
        print("\nWARNING: These tickers were not returned:")
        print(", ".join(missing_tickers))

    print("\nData validation report completed.")


def main():
    prices = download_prices()
    validate_prices(prices)


if __name__ == "__main__":
    main()