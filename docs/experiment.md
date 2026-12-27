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

## 02 · Stationarity and volatility clustering

Using the same snapshot, split prices before any statistical transformation. The 758 closes from 2016-12-27 to 2019-12-31 yield 757 daily log returns starting 2016-12-28. The first held-out session is 2020-01-02. Only the separate retrospective chart includes held-out returns.

Mean daily return was 0.04669%, median 0.06875% and sample standard deviation 0.80740%. Sample skewness was −0.7007 and Fisher excess kurtosis 5.4532 (Gaussian benchmark zero). The extremes were −4.18426% on 2018-02-05 and +4.84032% on 2018-12-26. These log percentages describe a left-skewed sample with substantial tail observations.

### Stationarity

| Series | Deterministic terms | ADF statistic | ADF p | AIC lags | KPSS statistic | KPSS p | Auto bandwidth |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Log price | Constant and linear trend | −2.7412 | 0.2194 | 8 | 0.3413 | <0.01 | 17 |
| Return | Constant | −10.3878 | 2.06e−18 | 7 | 0.0435 | >0.10 | 2 |

ADF tests a unit root against stationarity around the specified deterministic terms. AIC selects the number of lagged differences (749 effective observations each). KPSS reverses the null, testing stationarity with an automatic long-run variance bandwidth. Both KPSS results fall outside the lookup table. The JSON preserves the table endpoints and warning directions.

At 5%, ADF fails to reject a unit root in log prices and KPSS rejects trend stationarity. Returns reject the unit root and are compatible with level stationarity. Short samples, breaks and deterministic specification affect power. These tests cannot establish independence or constant conditional volatility.

### Dependence

The ACF measures correlation at one specific lag. Ljung-Box Q jointly tests zero autocorrelations from lag 1 through h with h degrees of freedom (no fitted mean model). The estimates use the unadjusted sample ACF.

| Series | h | ACF(h) | Q(h) | Nominal p |
| --- | ---: | ---: | ---: | ---: |
| returns | 5 | -0.0485 | 8.308 | 0.1401 |
| returns | 10 | -0.0151 | 21.629 | 0.01711 |
| returns | 20 | -0.0608 | 37.084 | 0.01143 |
| absolute | 5 | 0.1814 | 231.060 | 6.338e-48 |
| absolute | 10 | 0.1768 | 387.679 | 3.936e-77 |
| absolute | 20 | 0.1323 | 531.736 | 6.488e-100 |
| squared | 5 | 0.1241 | 129.661 | 2.808e-26 |
| squared | 10 | 0.1265 | 226.065 | 5.737e-43 |
| squared | 20 | 0.1058 | 292.414 | 2.854e-50 |

Lag-one ACF was -0.0358 for returns, 0.2737 for magnitudes and 0.2498 for squares. Large moves tend to cluster regardless of sign. The joint test on returns rejects at 10 and 20 lags at the nominal 5% level. This gives no trading rule or evidence of out-of-sample gains. Treat p-values as exploratory given conditional heteroskedasticity, heavy tails and multiple overlapping tests.

A synthetic intervention changed all prices from the cutoff onward. Every development statistic remained identical. No forecasting parameters were chosen.

## 03 · Causal predictors and forward variance

Using the original snapshot, 2,495 returns yield 2,436 rows of 35 predictors and 2,431 complete targets. Each expanding training set starts at the 2017-03-24 origin. We chose consecutive four-month validation blocks by origin. A fold may end with labels realized in the following block. The next refit independently restricts training to completed labels. The final validation target must end strictly before 2020.

| Fold | Last training origin | Last training label end | Train N | Validation origins | Validation N | Last validation label end |
| --- | --- | --- | ---: | --- | ---: | --- |
| 1 | 2018-12-24 | 2019-01-02 | 442 | 2019-01-02 to 2019-04-30 | 82 | 2019-05-07 |
| 2 | 2019-04-24 | 2019-05-01 | 524 | 2019-05-01 to 2019-08-30 | 86 | 2019-09-09 |
| 3 | 2019-08-26 | 2019-09-03 | 610 | 2019-09-03 to 2019-12-23 | 79 | 2019-12-31 |

There are 247 validation origins. Adjacent targets share four returns, so this is a small, dependent sample. No tuning or scoring has taken place.

The test calendar starts on 2020-01-02. That close reveals the label for 2019-12-24, which was excluded from validation but is now eligible for training. Four later pre-refit origins remain unavailable. Across 84 monthly blocks, training grows from 694 to 2,431 rows. The last block begins on 2026-12-01 and has no complete target. Of 1,738 test origins, 1,733 are scorable through 2026-11-23. These are counts of eligible dates, not model forecasts.

A separate check using direct five-term sums of squared log price ratios reproduced all 2,431 aligned targets. All 87 training boundaries matched the fifth preceding observed session. On synthetic data, changing every later price changed the forward target while leaving predictors and available training labels unchanged. Truncating the price history at the same close also reproduced all predictors through that close.

## 04 · Statistical benchmarks

Fixed HV20 and EWMA (decay 0.94) before scoring. The zero-mean normal GARCH(1,1) fit uses expanding histories of 758 to 2,495 observed returns, including each monthly refit close. Conditional variance h is in squared percentage points. At origin t the fitted state h[t] is the variance for today's return. Compute the next state once from the observed shock.

```text
h[1] = omega + alpha * (100 * r[t])² + beta * h[t]
h[j] = omega + (alpha + beta) * h[j-1]   for j = 2 through 5
forecast = mean(h[1], ..., h[5]) / 10000
```

Carry h[1] into the next close. This follows the [analytical variance recursion](https://arch.readthedocs.io/en/latest/univariate/forecasting.html). Enforce a positive intercept and nonnegative shock and state weights. Flag persistence within 1e-8 of unity and reject values above 1 + 1e-8. At unity a finite long-run variance cannot be assumed. The numerical policy allows 200 optimizer iterations, then a logged retry up to 1,000. Stop on repeated failure. Reject missing, non-finite or non-positive forecasts.

| Check on the original snapshot | Result |
| --- | ---: |
| Origins per model, 2020-01-02 through 2026-12-01 | 1,738 |
| Missing forecasts per model | 0 |
| Complete targets through 2026-11-23 | 1,733 |
| Monthly fits / failed attempts / boundary fits | 84 / 0 / 0 |
| Persistence minimum / median / maximum | 0.952613 / 0.981532 / 0.991145 |
| Maximum absolute error against arch at refits, all horizons in decimal variance | 2.67e-19 or less |

With arch 9.0.0, a separate fixed-parameter replay of all 1,738 origins agreed with the daily GARCH means to within 8.68e-19 in decimal variance. Direct 20-term averages and a seeded exponentially weighted calculation reproduced HV20 and EWMA. Synthetic tests changed or removed every future price and preserved all three forecast histories through the cutoff. The final five origins lack complete targets. Model accuracy and the primary research question remain open.
