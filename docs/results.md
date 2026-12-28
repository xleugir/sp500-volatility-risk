# Five-session forecast evaluation

Source SHA-256 `6eda7bffade20c0bbebc057deda82b1ae29c00778eeeca6035907907f85d34a2`.

Each model supplied 1,738 of 1,738 expected forecasts with zero missing. The last 5 targets are incomplete. Scores use 1,733 common origins from 2020-01-02 to 2026-11-23. Lower losses are better.

QLIKE uses decimal variance. MAE, RMSE and the conditional gap use annualized volatility percentage points. Below actual counts strict underestimates. The conditional gap averages actual minus forecast only on those dates.

The retrospective shock window runs from 2020-02-19 to 2020-04-30 by origin. Real-time stress means HV20 strictly above the prior 90% quantile with at least 252 past HV20 observations. Windows may overlap.

## All common origins (N = 1,733)

| Model | QLIKE | MAE | RMSE | Below actual | Below (%) | Mean gap when below |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| HV20 | 0.546037 | 6.4192 | 10.7786 | 701 | 40.45 | 7.026245 |
| EWMA | 0.502564 | 6.5167 | 10.5483 | 648 | 37.39 | 7.085999 |
| GARCH | 0.448011 | 5.9520 | 9.2816 | 606 | 34.97 | 6.743018 |
| Random Forest | 0.571369 | 6.2706 | 11.4994 | 601 | 34.68 | 8.032720 |
| XGBoost | 2,947,199.723193 | 6.8159 | 12.4346 | 634 | 36.58 | 8.921986 |

## Every fifth origin, offset zero (N = 347)

| Model | QLIKE | MAE | RMSE | Below actual | Below (%) | Mean gap when below |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| HV20 | 0.538315 | 6.3403 | 10.8522 | 146 | 42.07 | 6.666397 |
| EWMA | 0.493776 | 6.4897 | 10.6443 | 131 | 37.75 | 6.969531 |
| GARCH | 0.418607 | 6.0357 | 9.5421 | 119 | 34.29 | 6.903852 |
| Random Forest | 0.551761 | 6.5129 | 11.8159 | 120 | 34.58 | 8.190146 |
| XGBoost | 3,852,770.963591 | 6.9147 | 12.6367 | 128 | 36.89 | 9.004162 |

## 2020 shock window (N = 51)

| Model | QLIKE | MAE | RMSE | Below actual | Below (%) | Mean gap when below |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| HV20 | 1.841830 | 36.5979 | 42.6290 | 18 | 35.29 | 50.577167 |
| EWMA | 2.122317 | 34.4521 | 40.2959 | 21 | 41.18 | 44.309027 |
| GARCH | 1.285941 | 22.6888 | 30.6214 | 23 | 45.10 | 30.858857 |
| Random Forest | 5.441007 | 34.8938 | 47.2007 | 35 | 68.63 | 46.600064 |
| XGBoost | 50,043,159.614323 | 42.9318 | 50.4598 | 42 | 82.35 | 43.780141 |

## Calendar 2022 (N = 251)

| Model | QLIKE | MAE | RMSE | Below actual | Below (%) | Mean gap when below |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| HV20 | 0.271610 | 6.7576 | 8.5772 | 114 | 45.42 | 6.757579 |
| EWMA | 0.239896 | 6.4798 | 8.1880 | 106 | 42.23 | 6.921248 |
| GARCH | 0.270643 | 6.7166 | 8.7508 | 122 | 48.61 | 6.672324 |
| Random Forest | 0.290331 | 7.2770 | 9.9359 | 121 | 48.21 | 7.164433 |
| XGBoost | 0.385849 | 7.7396 | 10.8600 | 151 | 60.16 | 7.625946 |

## Real-time stress (N = 185)

| Model | QLIKE | MAE | RMSE | Below actual | Below (%) | Mean gap when below |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| HV20 | 0.699456 | 18.2634 | 25.7423 | 47 | 25.41 | 22.431723 |
| EWMA | 0.689778 | 17.7227 | 24.3793 | 44 | 23.78 | 24.502123 |
| GARCH | 0.406371 | 13.2986 | 19.5142 | 57 | 30.81 | 15.549918 |
| Random Forest | 1.516903 | 17.5970 | 28.7441 | 76 | 41.08 | 23.427871 |
| XGBoost | 26,738,495.590514 | 21.4144 | 31.7668 | 99 | 53.51 | 23.489877 |

## Outside real-time stress (N = 1,548)

| Model | QLIKE | MAE | RMSE | Below actual | Below (%) | Mean gap when below |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| HV20 | 0.527702 | 5.0037 | 7.1321 | 654 | 42.25 | 5.919123 |
| EWMA | 0.480190 | 5.1775 | 7.3166 | 604 | 39.02 | 5.817275 |
| GARCH | 0.452987 | 5.0740 | 7.1368 | 549 | 35.47 | 5.828641 |
| Random Forest | 0.458369 | 4.9170 | 7.0214 | 525 | 33.91 | 5.804089 |
| XGBoost | 103,924.700290 | 5.0712 | 7.2455 | 535 | 34.56 | 6.226246 |

## Relative gains on all common origins (%)

Positive means lower loss than the reference. NA indicates a zero reference.

| Reference | Model | QLIKE | MAE | RMSE |
| --- | --- | ---: | ---: | ---: |
| HV20 | HV20 | 0.000000 | 0.000000 | 0.000000 |
| HV20 | EWMA | 7.961631 | -1.518425 | 2.136536 |
| HV20 | GARCH | 17.952263 | 7.278447 | 13.888396 |
| HV20 | Random Forest | -4.639271 | 2.315229 | -6.688148 |
| HV20 | XGBoost | -539,743,542.903510 | -6.179689 | -15.364277 |
| GARCH | HV20 | -21.880266 | -7.849789 | -16.128368 |
| GARCH | EWMA | -12.176609 | -9.487407 | -13.647243 |
| GARCH | GARCH | 0.000000 | 0.000000 | 0.000000 |
| GARCH | Random Forest | -27.534622 | -5.352820 | -23.895205 |
| GARCH | XGBoost | -657,840,886.286091 | -14.514571 | -33.970652 |

## Paired QLIKE differences

Model minus GARCH. Circular block bootstrap, 2,000 draws, seed 42. Negative differences favor the tree model. Percentile intervals are descriptive.

| Model | Block length | Mean difference | 2.5% | 97.5% |
| --- | ---: | ---: | ---: | ---: |
| Random Forest | 20 | 0.123358 | -0.017408 | 0.351491 |
| Random Forest | 5 | 0.123358 | 0.016286 | 0.269562 |
| Random Forest | 60 | 0.123358 | -0.024939 | 0.402411 |
| XGBoost | 20 | 2,947,199.275182 | 162,006.657450 | 7,090,562.393457 |
| XGBoost | 5 | 2,947,199.275182 | 830,755.406201 | 5,760,625.040483 |
| XGBoost | 60 | 2,947,199.275182 | 0.009686 | 8,250,217.805535 |

## Variance floor attribution

- Random Forest had 0 predictions at the floor, accounting for 0.000000% of total QLIKE loss. All dates remain included.
- XGBoost had 18 predictions at the floor, accounting for 99.999980% of total QLIKE loss. All dates remain included.
