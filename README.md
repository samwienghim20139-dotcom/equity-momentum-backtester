# Equity Momentum Backtester

This project tests a simple rule-based equity momentum strategy using a broad set of large-cap U.S. and global quality names.

## Final strategy

The frozen strategy is the Candidate B setup:

- Lookback: 504 trading days
- Skip recent days: 5
- Selection: equal-weight top 7 names by momentum
- Rebalance frequency: monthly
- Execution: next trading day after the signal date
- Transaction cost: 0.10% per dollar traded

The framework also supports additional variants for research and optimization:

- Buy-and-hold mode: the selected equity basket is created once and not rebalanced thereafter.
- Diversified allocations: equity only, equity + gold, equity + bonds, or equity + gold + bonds.
- Gold and long-duration U.S. bond ETFs: GLD and EDV.

This configuration was selected as the final rule set after historical screening and then validated on untouched out-of-sample data.

## Key evidence

From the verified project results:

- Historical full-sample backtest CAGR: 16.64%
- Historical full-sample Sharpe: 0.738
- Out-of-sample 2022-2025 CAGR: 13.55%
- Out-of-sample SPY CAGR: 10.86%
- Outperformance vs SPY: +2.69% annualized CAGR

## Research outputs

- [research_report.md](research_report.md)
- [results/performance_summary.csv](results/performance_summary.csv)
- [results/out_of_sample_summary.csv](results/out_of_sample_summary.csv)
- [results/walk_forward_overall_summary.csv](results/walk_forward_overall_summary.csv)
- [results/optimization_results.csv](results/optimization_results.csv)

## Core files

- `backtest.py`: full-sample backtest and portfolio result export
- `out_of_sample.py`: freeze and untouched-data validation
- `optimize.py`: parameter sweep and optimization grid
- `walk_forward.py`: candidate walk-forward framework
- `config.py`: strategy and universe configuration

## Research status

The strategy is currently documented and validated as a viable momentum candidate for continued monitoring and future data refreshes.
