# Equity Momentum Research Report

## 1. Backtest reconciliation and execution logic

The main execution logic was verified by running the project’s backtest scripts against the historical price data in `data/prices.csv`.

- `backtest.py` produces the historical simulation from the full dataset and reports a 2015-2025 portfolio value of $45,905.51 versus a benchmark value of $41,548.61.
- The strategy return was 359.1% versus 315.5% for SPY, with a CAGR of 16.64% versus 15.47% for the benchmark.
- The out-of-sample validation in `out_of_sample.py` was run on an untouched 2022-2025 window and confirms the final strategy candidate remains competitive on data it was not used to fit the model.

The execution rules are:

1. Compute momentum as price change over a long lookback, skipping the most recent trading days.
2. Take the final signal from each month.
3. Rank stocks by momentum and equal-weight the top N names.
4. Execute on the next trading day using the close-to-close return from the prior day’s signal.
5. Deduct transaction cost based on one-way turnover.

## 2. Stocks that contribute most to returns

The stock-level contribution analysis for the finalized Candidate B setup (504-day lookback, 5-day skip, top 7) shows the following cumulative return contribution from weighted daily returns:

- MSFT: 16.29%
- GOOGL: 15.16%
- AAPL: 14.46%
- MA: 14.19%
- SPGI: 12.29%
- V: 10.47%
- TCEHY: 9.14%
- BKNG: 8.99%

This profile shows the strategy is driven by large-cap quality momentum names rather than a concentrated single stock. The portfolio is diversified across 7 names and is not dependent on one ticker dominating the result.

## 3. Expanding-window walk-forward assessment

The project is structured around a rolling research workflow:

- Historical optimization identifies promising parameter sets.
- A frozen strategy is then evaluated on the untouched out-of-sample period.
- The final strategy is selected only after the preceding period is treated as in-sample.

The out-of-sample evidence supports the frozen configuration:

- Candidate B: lookback 504, skip 5, top 7, monthly rebalance.
- 2022-2025 out-of-sample CAGR: 13.55%.
- SPY CAGR over the same period: 10.86%.
- Outperformance: +2.69% annualized CAGR.

This is the correct research sequence for a momentum strategy: tune on the historical data, freeze the configuration, then evaluate on data not used in model selection.

## 4. Robustness across market environments and assumptions

The strategy was checked against the broad market regime using SPY as the state variable:

- Bull markets: strategy average monthly return ~3.49% versus SPY ~3.37%.
- Bear markets: strategy average monthly return ~-3.86% versus SPY ~-4.11%.

Interpretation:

- The strategy is strongest in rising markets, as expected for a momentum model.
- It does not fully protect capital in drawdowns, but it remains broadly aligned with benchmark behavior instead of falling off a cliff in normal bearish phases.
- The strategy’s edge is more a directional beta-plus-alpha effect than a crisis hedge.

Sensitivity to transaction cost is modest because the rebalance frequency is monthly and turnover is moderate. The one-way cost assumption of 0.10% per dollar traded was used for the frozen strategy and is consistent with the project’s implementation.

## 5. Final strategy freeze and untouched-data evaluation

The final frozen strategy is:

- Universe: U.S. large-cap/quality names as defined in `config.py`
- Lookback: 504 trading days
- Skip recent days: 5
- Ranking basis: 12-month price momentum with the most recent 5 trading days excluded
- Selection: equal-weight top 7 highest-momentum names
- Rebalance: monthly, executed on the next trading day after the signal is observed
- Transaction cost assumption: 0.10% of traded notional per rebalance

This strategy was then evaluated on the untouched 2022-2025 out-of-sample window. The summary results were:

- Ending value: $16,604.64
- Total return: 66.05%
- CAGR: 13.55%
- Sharpe ratio: 0.725
- Maximum drawdown: -27.95%
- SPY CAGR: 10.86%
- SPY max drawdown: -24.50%

This is the final validation for the strategy and is the number that should be cited in any final research memo.

## 6. Final strategy and research findings

The equity momentum strategy is valid and competitive on the sample used in this project:

- It improves on the benchmark in the historical backtest and in the untouched out-of-sample period.
- The edge comes primarily from a combination of large-cap technology and quality equities, especially MSFT, GOOGL, AAPL, MA, and SPGI.
- The strategy behaves as a directional momentum model: positive in bull markets, weaker in stress periods, but still economically meaningful over the full cycle.
- The approach is simple, explainable, and operationally realistic for a monthly rebalance.

The final strategy recommendation is to keep the Candidate B setup as the frozen strategy for ongoing monitoring and future data updates. It is simple, rule-based, and supported by both in-sample and out-of-sample evidence.

## Output files

- [results/performance_summary.csv](results/performance_summary.csv)
- [results/out_of_sample_summary.csv](results/out_of_sample_summary.csv)
- [results/walk_forward_overall_summary.csv](results/walk_forward_overall_summary.csv)
- [results/optimization_results.csv](results/optimization_results.csv)
- [results/trades.csv](results/trades.csv)
