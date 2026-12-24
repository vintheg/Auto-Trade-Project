# Review of the five retained policies

**Decision: keep all five in research.** In the completed one-time test, buy-and-hold earned a median +0.67% after costs over 14 ten-session windows. Overnight gate earned +0.26%, with a worst window of −0.79%. Auction pressure earned −0.49%, with a worst window of −3.27%. The other three did not meet the validation gate. These are independent $10,000 simulations; chaining their returns would describe a different experiment.

## Model and selection

The five policies use a hand-built rule to nominate one stock or ETF, then a small DQN to accept that exposure or hold cash. The original six-action DQN could also choose the instrument. The tournament credited 100 times the net log equity change at each 65-minute decision. With a finite episode and gamma of one, total reward is exactly 100 times the episode log return. This rewards final wealth but places no separate penalty on drawdown. A larger numerical reward changes optimizer behavior; it supplies no new market information.

Three seeds measure initialization and sampling variation. All three tournament rounds reused four validation windows; the 90 fits do not provide 90 independent tests. Keeping five policies by rank can retain losers. Positive performance under both cost settings was a separate requirement for entry to the holdout. A future comparison of revised policies needs a newly reserved date range.

**Implemented: equal feature histories.** Previously, training computed features over the full training split before sampling an episode. The evaluator rebuilt them on each ten-session block. A rolling signal could therefore start trained episodes fully initialized but spend part of validation warming up. New tournament runs compute features inside each sampled episode and record the convention in the config. This changes the next run's inputs. Frozen checkpoints and published scores still describe the original experiment.

**Implemented: rule-only controls.** A new validation diagnostic always accepts each eligible target on exactly the same clock and executes it through Backtrader with the same whole-share sizing, fees, spread and slippage. The comparator is the saved median DQN seed in each window. The table shows medians across the four windows at standard costs; the paired improvement is computed within each window before taking its median.

| Policy | Learned gate | Rule alone | Paired improvement |
|---|---:|---:|---:|
| Auction pressure | +0.46% | −6.03% | +5.06 pp |
| Overnight gate | +0.34% | −1.59% | +1.93 pp |
| Time reversal | 0.00% | −0.50% | +0.50 pp |
| Concentration | −0.32% | −1.73% | +1.19 pp |
| Changepoint | −0.61% | −3.68% | +2.63 pp |

Better returns than an always-accept rule can come from spending less time invested. Demonstrating timing skill would require a prespecified exposure-matched control. The new diagnostic never reads test bars. Reproduce it with `python -m rl_research.strategy_review artifacts/evolution/round-3 OUTPUT.csv`.

## Strategy evidence and next experiments

| Policy | What this bot actually trades | Published analogue and research implication |
|---|---|---|
| Overnight gate | On regular sessions the last block decision after the 14:55 NY bar can enter SPY at 15:00. A next-session exit after the first bar fills at 09:35. The return includes late-day, overnight and opening exposure. | New York Fed researchers studied intranight S&P futures drift around foreign market openings and later reported decay. Attribute close-to-close returns into late-day, gap and opening components before inferring an overnight premium. [Original study](https://www.newyorkfed.org/research/staff_reports/sr917) · [Follow-up](https://libertystreeteconomics.newyorkfed.org/2026/07/the-disappearing-overnight-drift/) |
| Auction pressure | Ranks the volume-weighted location of each completed close within its intraday bar range. The inputs contain trades aggregated into OHLCV bars. Median holdout turnover was 16.49 times starting capital per window. | Cont, Kukanov and Stoikov measured order-book events at the best quotes, including cancellations. Calling this signal a **close-location proxy** accurately describes the available data. Evaluate a minimum holding period on fresh development data before adding complexity. [Order-book study](https://arxiv.org/abs/1011.6402) |
| Time reversal | Estimates a rebound after negative 65-minute blocks at a matching clock slot. Eight of 12 validation seed/window portfolios made zero trades. | Heston, Korajczyk and Sadka found daily-clock **continuation** using half-hour intervals, as well as shorter-horizon reversal. A zero median here gives little evidence about either mechanism. Compare continuation and reversal on the same clock and log the number of qualifying historical observations. [Intraday patterns](https://arxiv.org/abs/1005.3535) |
| Concentration | Sums squared shares of absolute return activity across five instruments, then switches between broad SPY exposure and a stock leader. ETFs and their underlying stocks overlap. | The HHI provides the concentration formula. The choice of return activity as its input and the 0.27 threshold are project hypotheses. A simple SPY trend filter on the same schedule would isolate the value of the rotation. [HHI definition](https://www.justice.gov/atr/herfindahl-hirschman-index) |
| Changepoint | Accumulates positive volatility-standardized return surprises, resets on a threshold crossing and decays the asset score afterward. | Page's CUSUM detects distribution changes; detecting a shift alone does not establish profitable continuation. Measure false triggers and post-trigger returns against a fixed trend filter. Published time-series momentum research used substantially longer horizons and a broader futures universe. [Page](https://doi.org/10.1093/biomet/41.1-2.100) · [Time-series momentum dataset](https://www.aqr.com/Insights/Datasets/Time-Series-Momentum-Original-Paper-Data) |

## Data, execution and forward readiness

- Signals use completed bars and the independent broker fills at the next open. The Gymnasium and Backtrader parity fixtures establish accounting consistency. A five-minute OHLCV bar cannot establish the actual bid, ask, opening fill probability or market impact of an individual order.
- IEX regular-session filtering kept 548 complete training sessions and 145 complete validation sessions. The consecutive-session requirement yielded four validation windows. Missing-session exclusions can change the market conditions represented. Freeze window dates before evaluating another candidate and report excluded sessions by symbol when recollecting data.
- Whole-share portfolios can retain cash after allocation. Price-only returns exclude dividends and interest. Open positions are marked at the last close, so terminal liquidation costs are absent. Doubled slippage stresses only one cost component.
- The random and moving-average baselines can act every five minutes. Their turnover is an imperfect benchmark for a bot acting every 65 minutes. The rule-only controls correct that cadence difference for attribution. For a new experiment, prespecify both a cadence-matched random gate and an equal-risk passive comparator, and report exposure, turnover and worst-window drawdown alongside return.
- Continue with simulation until new frozen dates and realistic execution tests support promotion. An approved forward run would additionally require isolated accounts, reconciliation, daily loss limits and a tested kill switch. This review changes research tooling only.
