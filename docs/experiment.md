# Experiment log

## 01 · Data validation and returns

The primary comparison is fixed before modeling. Compare each tree model with GARCH(1,1) by mean paired QLIKE over identical five-session targets. No hyperparameters or models were selected at this stage.

Source: [S&P Dow Jones Indices LLC, S&P 500 via FRED](https://fred.stlouisfed.org/series/SP500). Price index, dividends excluded. Download date unknown. The source remains local and read-only to the pipeline.

SHA-256: `6eda7bffade20c0bbebc057deda82b1ae29c00778eeeca6035907907f85d34a2`

| Audit item | Observed |
| --- | ---: |
| First and last valid close | 2016-12-27 to 2026-12-01 |
| Source rows | 2,591 |
| Rows with no price | 95 |
| Positive finite closes | 2,496 |
| Decimal log returns | 2,495 |
| Weekdays missing entirely from the file | 0 |
| Longest interval between closes | 4 calendar days |

Of the 95 missing prices, 51 fell on Monday, 4 on Tuesday, 7 on Wednesday, 16 on Thursday and 17 on Friday. No two were on consecutive calendar days. There were no weekend closes. A weekend plus one adjacent holiday can produce a four-day interval. No longer interval was flagged. These checks do not certify an exchange calendar.

Validate dates before dropping missing prices. For example, observed closes of 100 and 110 separated by a blank yield one return of ln(1.1). Filling the blank would insert a zero and change the observation count, variance estimates and horizon alignment.

The independent standard-library audit and the package agreed on the fingerprint, date range and counts. The standalone HV20 check returned 1,733 origins from 2020-01-02 through 2026-11-23, MAE 6.419217 and RMSE 10.778553 annualized volatility percentage points, and QLIKE 0.546037. These are regression checks for later work. No test-period scores were used for selection.

Synthetic tests include an intervention on every price after a cutoff. Earlier returns were invariant. Feature, target and forecast leakage checks belong to later milestones.
