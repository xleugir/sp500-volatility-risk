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

## 05 · Walk-forward tree regressors

The same 35 close-time predictors and daily variance target were used for both estimators. Multiply the target by 10,000 during fitting and divide by 10,000 at prediction. This is a fixed unit convention and can affect the strength of tree regularization. Fit squared-error regressors and select by normalized QLIKE on decimal variances. Use the original three folds, one fit at each fold start. Freeze winners before any test forecasts. No early stopping or model selection on test outcomes.

- RF uses 300 bootstrap trees. Minimum is the minimum sample count per leaf.
- XGB uses 200 histogram trees, learning rate 0.03 and reg:squarederror. Minimum is min_child_weight, a lower bound on child Hessian mass.
- Both use CPU, two threads and seed 42. The reference run used Python 3.12.10, NumPy 2.5.5, pandas 3.1.2, scikit-learn 1.10.0 and XGBoost 3.5.0.

### Development QLIKE only

| Family | Depth | Minimum | Jan–Apr (82) | May–Aug (86) | Sep–Dec (79) | Pooled (247) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| RF | 4 | 5 | 0.616865 | 0.483769 | 0.549359 | 0.548933 |
| RF | 4 | 20 | 0.454147 | 0.411738 | 0.492477 | 0.451641 |
| RF | 8 | 5 | 0.607163 | 0.459572 | 0.589440 | 0.550106 |
| RF | 8 | 20 | 0.465202 | 0.391546 | 0.512706 | 0.454750 |
| XGB | 2 | 5 | 0.675520 | 0.507078 | 0.413229 | 0.532981 |
| XGB | 2 | 15 | 0.551633 | 0.514291 | 0.382434 | 0.484515 |
| XGB | 3 | 5 | 0.709262 | 0.667298 | 0.492963 | 0.625470 |
| XGB | 3 | 15 | 0.565278 | 0.751277 | 0.444719 | 0.591479 |

The smallest pooled loss within each family selects RF depth 4 with 20 samples per leaf and XGB depth 2 with child weight 15. No validation prediction needed the 1e-12 floor. The two RF depths with 20 samples per leaf differ by only 0.00311 in pooled loss and their order changes across folds. The 247 observations overlap and come from a single year. These selection losses cannot establish superiority over GARCH.

### Frozen monthly settings and numerical audit

The reference Windows run took 501.00 seconds, including 34.52 seconds through selection. The 84 monthly fit and prediction calls per model took 414.47 seconds for RF and 50.32 seconds for XGB in total. Both cover exactly the same 1,738 dates as the three benchmarks. The last five dates have incomplete targets. All 84 refit boundaries match the feature calendar. Rebuilding the models using only prices through each refit and predictors through each requested close reproduced six predictions for 2020-03-16, 2022-10-14 and 2026-12-01 within 3e-20 absolute decimal variance.

RF needed no corrections. XGB produced 18 negative raw forecasts, independently reproduced across April (7), May (6), June (3) and September (2) of 2020. All 18 belong to the 1,733 scorable origins. Squared-error boosting allows negative additive predictions even on a positive target. The predeclared 1e-12 decimal variance floor keeps QLIKE defined but can lead to extremely large penalties for underestimation. Keep these dates in the primary evaluation and report their impact. No retuning or substitution was performed.

## 06 · Paired forecast evaluation

Used the completed forecast files from the original snapshot without further fitting. All 1,738 origins matched the source calendar in both files. Only the five incomplete forward windows were ineligible. [Generated results](results.md) include all metrics, relative gains, counts and underestimation gaps. At each origin compare mean squared returns over the next five sessions with the forecast. QLIKE uses variance. MAE and RMSE use the annualized square roots. The reference HV20 scores match the separate standard-library audit to 1e-6.

GARCH achieved the lowest observed mean QLIKE, MAE and RMSE. The paired Random Forest excess QLIKE was 0.123358. For each model, draw uniform starting positions with replacement and wrap contiguous blocks of loss differences around the sample end. Trim the last block to 1,733 observations. Percentiles 2.5 and 97.5 of 2,000 replicate means give descriptive bounds (seed 42). The primary 20-session and sensitivity 60-session intervals include zero. The 5-session interval excludes zero. Serial dependence, regime shifts and limited crisis histories restrict generalization. Taking every fifth origin starting at the first retains 347 non-overlapping targets and the same QLIKE ranking.

The retrospective 2020 shock window favored GARCH. EWMA had the lowest mean QLIKE in 2022. The real-time regime uses today's trailing mean of 20 squares strictly above the expanding 90th percentile through yesterday, after 252 prior HV20 values. It includes development history. No test origins lacked a threshold. The 185 stress origins account for 96.10% of the net sum of RF minus GARCH losses. Outside stress RF has lower MAE and RMSE but slightly higher QLIKE. This decomposition is descriptive. It does not test a switching strategy.

All 18 corrected XGBoost predictions remain in the evaluation. They account for 99.99998% of its loss because realized variance divided by 1e-12 can be enormous. The broad bootstrap range reflects the concentration of these errors. The result concerns this specific regression and floor convention. No models or evaluation windows were changed.

A separate check rebuilt the five-term targets from price ratios, recomputed all 15 overall metrics and reproduced all 185 stress flags using prior empirical quantiles. A second implementation using circular block sums reproduced the six paired intervals.

## Milestone 6 bis — exploratory Gamma regression

The original floor failures motivated a separate positive-link model after inspection of the evaluation period. The [Gamma report](gamma.md) records all eight configurations and their results. G3 won on 247 development origins (QLIKE 0.432934). The gap between fitted and validation losses warrants caution. No evaluation losses entered selection.

All 84 refits satisfied the label-end cutoff. An independent calculation from log price differences reproduced QLIKE 0.588408 on 1,733 common origins. No Gamma forecast needed flooring. Higher stress losses outweighed lower non-stress losses versus GARCH. The primary paired interval spans zero. Original forecast files, evaluation summary and published results retained their hashes. Future unseen data are needed for confirmation.

## Milestone 7 — five-session market risk

The [risk tables](risk.md) use the original five streams, including the original XGBoost floor corrections. Gamma remains exploratory. No thresholds were tuned against realized losses. The primary grid starts at the first forecast close and advances by five observed sessions. All five offsets were independently checked using price ratios, standard normal quantiles and binomial log probabilities for 50 model-level-offset combinations.

At 95%, GARCH and XGBoost each had 18 hits in 347 windows, but mean realized log losses on their respective hits were 4.5319% and 5.6819%. At 99%, the asymptotic Kupiec p-values for HV20 and XGBoost were 0.03669 and 0.01289. These are individual tests without multiplicity adjustment. Exact binomial intervals and asymptotic likelihood tests can disagree in small tails. All primary independence tables had sparse expected transitions.

For GARCH at 99%, mean loss exceeded mean predicted ES on four hits by 0.6421 log percentage points. The all-window residual was −0.53853 points. Severity estimates are noisy and calendar-sensitive. The full and reset drawdowns share the same 2020 episode.

## Milestone 8 — local Streamlit dashboard

The four Plotly views read the original five streams by snapshot digest. The reference run displayed 1,733 completed origins, GARCH QLIKE 0.448011, 18 primary 95% breaches in 347 windows and the 2020 drawdown of −33.925%. Five pending origins are kept outside the scores. The last close has its own view with annualized volatility, five-session standard deviation and conditional risk estimates.

Offline Streamlit tests use synthetic prices with an intentionally different final forecast. They exercise missing inputs, filters, navigation, an interrupted risk run, unit conversion and preservation of artifact timestamps. No deployment or retraining is required for interaction.

## 09 · Reproduction audit

The Python 3.12.10 environment matched all 53 pinned versions. A new full run including the separate Gamma experiment reproduced both published evaluation and risk tables. All three development folds ended before 2020 and all 84 monthly training boundaries per supervised run satisfied the label cutoff. GARCH retained mean QLIKE 0.448011 on 1,733 common origins. The synthetic smoke run used 564 generated closes and two monthly fits. Its 37 scored origins are excluded from the empirical analysis.

The baseline and Gamma forecast files matched earlier SHA-256 digests. The joint ML file and downstream daily evaluation and risk files differed. Across the six nonempty samples and six models, the largest absolute change in QLIKE, MAE or RMSE was 1.78 × 10⁻¹⁵, in overall Random Forest RMSE. The original daily rows were unavailable for a pairwise comparison. Ten predictions with the same fitted January 2020 forest and two workers showed a maximum spread of 5.42 × 10⁻²⁰ in variance. Three serial predictions had zero spread. This is consistent with floating-point summation order. Compare numerical results with tolerance and audit calendar and breach counts separately.
