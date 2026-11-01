# Equity Momentum Strategy Summary Report

## Executive summary

This project evaluates a rule-based equity momentum strategy using a broad set of large-cap quality stocks and selective diversification into gold. The strategy ranks stocks by relative price momentum over a long lookback period and selects the top N names to be equal-weighted and rebalanced on a schedule. The results show that the strategy is economically meaningful and competitive with SPY on both full-sample and out-of-sample data, with the strongest recent candidates favoring the equity + gold allocation.

The current best-performing configuration from the updated optimization grid is:

- Lookback: 252 trading days
- Skip: 5 trading days
- Top N: 7
- Frequency: Monthly
- Rebalance: Yes
- Allocation: Equity + Gold
- CAGR: ~20.87%
- Sharpe ratio: ~1.16
- Maximum drawdown: ~-25.88%

This compares favorably with the baseline SPY CAGR of ~15.45% over the same period, while maintaining a strong risk-adjusted profile.

## 1. Backtest reconciliation and execution logic

The backtest logic is internally consistent and transparent:

1. Momentum is calculated as the ratio of the price after skipping the most recent days to the price from the earlier lookback period, minus 1.
2. The final signal of each month or quarter is retained.
3. Stocks are ranked by momentum, and the top N names are selected.
4. The selected names are equal-weighted and executed on the next trading day.
5. Transaction costs are deducted according to one-way turnover.

This is consistent with a realistic trading implementation, and it allows the strategy to remain simple and explainable.

The original frozen strategy (legacy Candidate B) produced the following full-sample results:

- Strategy CAGR: 16.64%
- Benchmark CAGR (SPY): 15.47%
- Strategy total return: 359.1%
- SPY total return: 315.5%
- Portfolio value: $45,905.51
- Benchmark value: $41,548.61

This confirms that the base strategy adds value before considering the newer diversified allocation experiments.

## 2. Stocks / Bonds / Equities that contribute most to returns

The stock-level return contribution analysis for the legacy Candidate B setup showed that returns were driven by a set of large-cap quality names rather than a single concentrated position. The largest contributors were:

- MSFT
- GOOGL
- AAPL
- MA
- SPGI
- V
- TCEHY
- BKNG

This is consistent with a momentum strategy built on secular quality growth equities. The strategy is diversified across multiple names, which reduces single-stock concentration risk.

Under the expanded optimization framework, the strongest candidates shifted toward an equity + gold portfolio rather than pure equity-only or bond-heavy exposure, indicating that gold improved the risk-adjusted outcome without materially reducing the return profile.

## 3. Expanding-window walk-forward assessment

The project evaluates strategy robustness through an expanding-window walk-forward test. This matters because momentum models can look good in-sample but fail under shifting regimes.

The walk-forward results show:

- Candidate B CAGR: 17.87%
- SPY CAGR: 15.00%
- Candidate B Sharpe: 0.80
- SPY Sharpe: 0.78
- Candidate B max drawdown: -35.17%
- SPY max drawdown: -33.72%

This indicates that the strategy remains competitive when evaluated over rolling windows rather than only on a single historical sample. The outperformance is not purely a statistical artifact of one time period.

## 4. Robustness across market environments and assumptions

The strategy was assessed across broad market conditions using SPY as the regime benchmark:

- Bull markets: strategy average monthly return ~3.49% vs SPY ~3.37%
- Bear markets: strategy average monthly return ~-3.86% vs SPY ~-4.11%

This pattern is typical of momentum models: they tend to work best in rising markets, but they can underperform in sharp downturns. The strategy does not fully hedge drawdowns, but it remains broadly aligned with market behavior rather than collapsing in normal bearish phases.

Transaction cost sensitivity remains manageable because of the moderate rebalancing frequency. The project assumes a one-way cost of 0.10% on traded notional, which is reasonable for a monthly rebalance model.

## 5. Final strategy freeze and untouched-data evaluation

The original frozen strategy was:

- Lookback: 504 trading days
- Skip recent days: 5
- Selection: top 7 names by momentum
- Rebalance: monthly
- Execution: next trading day after the signal date
- Transaction cost: 0.10%

This frozen strategy was then evaluated on an untouched 2022-2025 window and delivered:

- Total return: 66.05%
- Ending value: $16,604.64
- CAGR: 13.55%
- Sharpe ratio: 0.725
- Max drawdown: -27.95%
- SPY CAGR: 10.86%
- SPY max drawdown: -24.50%

This is the strongest evidence that the strategy is not merely optimized to the historical sample. It still outperformed on unseen data.

## 6. Final strategy and research findings

The main research conclusion is that the equity momentum framework is valid, operationally simple, and competitive with the benchmark across both historical and out-of-sample periods.

The current strongest strategy from the expanded optimization grid is:

- 252-day lookback
- 5-day skip
- top 7 names
- monthly rebalance
- equity + gold allocation

This configuration produced the best combined ranking on the project’s multi-factor score, with:

- CAGR: ~20.87%
- Sharpe: ~1.16
- Volatility: ~17.80%
- Max drawdown: ~-25.88%

This newer configuration is stronger than the legacy baseline on the risk-adjusted metrics and suggests that gold adds meaningful diversification benefits without materially diluting the strategy’s growth profile.

Overall, the findings support the conclusion that the momentum strategy remains a sound framework for continued monitoring, with the equity + gold allocation being the most promising current variant for future work.

## Research outputs

- [research_report.md](research_report.md)
- [results/performance_summary.csv](results/performance_summary.csv)
- [results/out_of_sample_summary.csv](results/out_of_sample_summary.csv)
- [results/walk_forward_overall_summary.csv](results/walk_forward_overall_summary.csv)
- [results/optimization_results.csv](results/optimization_results.csv)
- [results/top5_candidates_summary.csv](results/top5_candidates_summary.csv)
- [results/top5_candidates_vs_spy.png](results/top5_candidates_vs_spy.png)
