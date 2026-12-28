# Five-session market risk

Snapshot `6eda7bffade20c0bbebc057deda82b1ae29c00778eeeca6035907907f85d34a2`. The 1738 origins run from 2020-01-02 to 2026-12-01. Outcomes end at origin 2026-11-23. The last five forecasts remain unscored.

Long-index loss is minus 100 times the next five log returns summed. Under conditional normality, zero drift and uncorrelated returns, s = 100 sqrt(5 × forecast daily variance), VaR = s z and ES = s φ(z)/(1 − c), where z is the standard normal quantile at c. Losses, VaR and ES use log percentage points. Heavy tails and dependence can invalidate this approximation.

## Primary coverage

Take the first forecast and every fifth session thereafter. A hit requires loss strictly above VaR. Intervals are exact 95% binomial intervals under independent trials. Kupiec tests the nominal hit rate. Christoffersen tests first-order independence. Both likelihood ratios use asymptotic chi-square p-values with one degree of freedom. Transitions are ordered 00/01/10/11. Sparse means an expected cell count below five under independence. Treat these p-values as weak diagnostics. Empty margins make the independence test undefined. Few expected hits at 99% limit power. Failure to reject does not establish calibration.

| Model | Level | N | Expected | Hits | Rate | 95% interval | Kupiec LR / p | Transitions | Independence LR / p | Status |
|---|---:|---:|---:|---:|---:|---|---|---|---|---|
| HV20 | 95% | 347 | 17.35 | 24 | 6.92% | 4.48%–10.12% | 2.4092 / 0.12062 | 301/21/21/3 | 1.032 / 0.30969 | sparse |
| HV20 | 99% | 347 | 3.47 | 8 | 2.31% | 1.00%–4.49% | 4.3646 / 0.036693 | 330/8/8/0 | 0.37873 / 0.53828 | sparse |
| EWMA | 95% | 347 | 17.35 | 19 | 5.48% | 3.33%–8.42% | 0.16044 / 0.68875 | 311/16/16/3 | 2.8789 / 0.089747 | sparse |
| EWMA | 99% | 347 | 3.47 | 6 | 1.73% | 0.64%–3.73% | 1.5299 / 0.21612 | 334/6/6/0 | 0.21178 / 0.64538 | sparse |
| GARCH | 95% | 347 | 17.35 | 18 | 5.19% | 3.10%–8.07% | 0.025336 / 0.87353 | 310/18/18/0 | 1.9766 / 0.15975 | sparse |
| GARCH | 99% | 347 | 3.47 | 4 | 1.15% | 0.31%–2.93% | 0.077936 / 0.78011 | 338/4/4/0 | 0.093569 / 0.75969 | sparse |
| rf | 95% | 347 | 17.35 | 19 | 5.48% | 3.33%–8.42% | 0.16044 / 0.68875 | 310/17/17/2 | 0.79629 / 0.37221 | sparse |
| rf | 99% | 347 | 3.47 | 7 | 2.02% | 0.81%–4.11% | 2.801 / 0.094207 | 333/6/6/1 | 2.4191 / 0.11986 | sparse |
| xgb | 95% | 347 | 17.35 | 18 | 5.19% | 3.10%–8.07% | 0.025336 / 0.87353 | 312/16/16/2 | 1.0473 / 0.30614 | sparse |
| xgb | 99% | 347 | 3.47 | 9 | 2.59% | 1.19%–4.87% | 6.1848 / 0.012886 | 329/8/8/1 | 1.5119 / 0.21885 | sparse |

## Tail severity

Loss and ES means use the same hits. The residual averages ES − VaR − max(loss − VaR, 0)/(1 − c) over all primary observations. Joint calibration implies zero expectation. This is a descriptive diagnostic.

| Model | Level | Hits | Mean loss | Mean ES | Residual |
|---|---:|---:|---:|---:|---:|
| HV20 | 95% | 24 | 4.5485 | 4.3559 | -0.50176 |
| HV20 | 99% | 8 | 5.0678 | 4.9078 | -1.0084 |
| EWMA | 95% | 19 | 5.0263 | 4.6352 | -0.44207 |
| EWMA | 99% | 6 | 5.8479 | 5.67 | -0.73132 |
| GARCH | 95% | 18 | 4.5319 | 4.5857 | 0.11087 |
| GARCH | 99% | 4 | 4.904 | 4.2619 | -0.53853 |
| rf | 95% | 19 | 5.3638 | 4.8021 | -0.68828 |
| rf | 99% | 7 | 7.261 | 6.1609 | -2.9948 |
| xgb | 95% | 18 | 5.6819 | 4.5234 | -1.1942 |
| xgb | 99% | 9 | 6.711 | 5.4199 | -4.3589 |

## Calendar sensitivity

Cells give hits / N for each starting offset. Each column uses its own non-overlapping sample. Do not pool columns. The final column is overlapping daily monitoring only.

| Model | Level | 0 | 1 | 2 | 3 | 4 | Daily |
|---|---:|---:|---:|---:|---:|---:|---:|
| HV20 | 95% | 24/347 | 22/347 | 25/347 | 27/346 | 18/346 | 116/1733 |
| HV20 | 99% | 8/347 | 9/347 | 10/347 | 8/346 | 10/346 | 45/1733 |
| EWMA | 95% | 19/347 | 18/347 | 19/347 | 23/346 | 20/346 | 99/1733 |
| EWMA | 99% | 6/347 | 7/347 | 7/347 | 6/346 | 9/346 | 35/1733 |
| GARCH | 95% | 18/347 | 14/347 | 16/347 | 22/346 | 17/346 | 87/1733 |
| GARCH | 99% | 4/347 | 6/347 | 6/347 | 8/346 | 7/346 | 31/1733 |
| rf | 95% | 19/347 | 14/347 | 17/347 | 22/346 | 21/346 | 93/1733 |
| rf | 99% | 7/347 | 8/347 | 9/347 | 9/346 | 9/346 | 42/1733 |
| xgb | 95% | 18/347 | 17/347 | 17/347 | 26/346 | 18/346 | 96/1733 |
| xgb | 99% | 9/347 | 7/347 | 10/347 | 12/346 | 10/346 | 48/1733 |

## Price index drawdown

Price divided by its running high minus one. The test high resets at the first forecast. This describes the index, independent of any trading strategy.

| Period | Minimum | Peak | Trough | First recovery |
|---|---:|---|---|---|
| full | -33.9250% | 2020-02-19 | 2020-03-23 | 2020-08-18 |
| test | -33.9250% | 2020-02-19 | 2020-03-23 | 2020-08-18 |
