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
