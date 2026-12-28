# Exploratory XGBoost Gamma comparison

The original [five-model evaluation](results.md) prompted this experiment. Its 18 floored XGBoost forecasts concentrated almost all of the squared-error model's QLIKE. The 2020–2026 period has already been inspected. This comparison is descriptive and needs independent replication on future data.

## Motivation and selection

For a positive variance target y and prediction h, Gamma regression uses a log link, h = exp(score). Its per-observation loss log(h) + y/h differs from QLIKE by a term depending only on y. Unit Gamma deviance equals twice QLIKE above the numerical floor. This motivates the loss without assuming that realized variance actually follows a Gamma distribution. Training rejects zero targets. Both tree objectives use the same variance scale factor of 10,000, reversed for scoring.

The eight rows in config.toml use CPU histogram trees, two threads, seed 42, learning rate 0.03 and no early stopping. Child weight constrains the sum of Hessians. It is not a minimum sample count. Fractions apply to rows and columns per tree.

| ID | Trees | Depth | Child weight | Rows | Columns | L1 | L2 | Validation QLIKE |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| G1 | 200 | 2 | 15 | 1 | 1 | 0 | 1 | 0.447994 |
| G2 | 200 | 2 | 15 | 0.8 | 0.8 | 0 | 1 | 0.447921 |
| G3 | 200 | 2 | 15 | 0.8 | 0.8 | 0 | 5 | 0.432934 |
| G4 | 300 | 2 | 15 | 0.8 | 0.8 | 0.01 | 5 | 0.455601 |
| G5 | 300 | 3 | 15 | 0.8 | 0.8 | 0.01 | 5 | 0.490398 |
| G6 | 300 | 2 | 10 | 0.8 | 0.8 | 0.01 | 5 | 0.443397 |
| G7 | 400 | 2 | 15 | 0.8 | 0.8 | 0.01 | 10 | 0.460431 |
| G8 | 400 | 3 | 20 | 0.8 | 0.8 | 0.01 | 10 | 0.496896 |

G3 minimized pooled loss on 247 origins. The selection file was written before monthly forecasting. All validation targets end by 2019-12-31. Each fit uses only labels complete by the first prediction close.

| Validation origins | Train N | Validation N | Train QLIKE | Validation QLIKE |
| --- | ---: | ---: | ---: | ---: |
| 2019-01-02 to 2019-04-30 | 442 | 82 | 0.220416 | 0.406788 |
| 2019-05-01 to 2019-08-30 | 524 | 86 | 0.225536 | 0.509587 |
| 2019-09-03 to 2019-12-23 | 610 | 79 | 0.249029 | 0.376627 |

In-sample loss is optimistic in every fold. Overfitting is plausible, but three short folds with overlapping labels cannot separate it from changes in volatility. G3 also changes sampling and regularization relative to the original XGBoost run, so the improvement cannot be attributed entirely to the loss.

## Common calendar

84 monthly expanding fits generated 1,738 positive forecasts with zero missing and zero floored. The minimum raw daily variance was 0.0000162604. Five incomplete targets were excluded. The common scoring window runs from 2020-01-02 through 2026-11-23. MAE and RMSE use annualized volatility percentage points.

| Model | QLIKE | MAE | RMSE |
| --- | ---: | ---: | ---: |
| HV20 | 0.546037 | 6.419217 | 10.778553 |
| EWMA | 0.502564 | 6.516688 | 10.548265 |
| GARCH | 0.448011 | 5.951998 | 9.281585 |
| Random Forest | 0.571369 | 6.270598 | 11.499439 |
| XGBoost squared error | 2947199.723193 | 6.815905 | 12.434600 |
| XGBoost Gamma | 0.588408 | 5.919515 | 11.072436 |

| Sample | N | Gamma QLIKE | GARCH QLIKE | Gamma MAE | Gamma RMSE | Gamma underestimates |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| all | 1733 | 0.588408 | 0.448011 | 5.919515 | 11.072436 | 688 |
| every_fifth | 347 | 0.533709 | 0.418607 | 5.936185 | 11.108153 | 141 |
| covid | 51 | 6.924361 | 1.285941 | 38.107525 | 49.043601 | 50 |
| year_2022 | 251 | 0.296240 | 0.270643 | 6.671264 | 8.995674 | 130 |
| stress | 185 | 1.890811 | 0.406371 | 16.598075 | 27.680010 | 104 |
| normal | 1548 | 0.432760 | 0.452987 | 4.643330 | 6.759046 | 584 |

Stress uses HV20 above its prior expanding 90th percentile with 252 prior observations required. Normal is its complement here. The COVID window (2020-02-19 through 2020-04-30) and 2022 are retrospective and can overlap these groups. Every fifth origin starts with the first scored origin.

Gamma has the lowest overall MAE but loses to GARCH on QLIKE by 31.34%. Its advantage outside stress is outweighed by large errors during stress. In the COVID window it underestimates 50 of 51 targets. Shallow trees can struggle to extrapolate beyond earlier volatility levels. This is a possible explanation, not an identified cause.

The paired mean QLIKE difference (Gamma minus GARCH) is +0.140397. Circular block bootstrap with 2,000 draws and seed 42 gives the following descriptive 95% intervals.

| Block length | Lower | Upper |
| ---: | ---: | ---: |
| 20 | -0.036214 | 0.436720 |
| 5 | 0.008427 | 0.332051 |
| 60 | -0.048450 | 0.507401 |

The primary 20-session interval spans zero. Inference is sensitive to block length. There is no evidence of a robust Gamma advantage.

## Reproduction

Use the reference snapshot and locked environment from the README. Run the first command only if the original forecast files are absent.

```powershell
.\.venv\Scripts\python.exe -m volatility.run --data data/raw/SP500.csv --baselines --ml
.\.venv\Scripts\python.exe -m volatility.run --data data/raw/SP500.csv --gamma
```

Local files under `artifacts/gamma/<sha256>/` contain selection.json, refits.json, forecasts.csv, comparison.json and summary.json. The refit journal uses the shared xgb estimator key. Tables above use selection.json and comparison.json. The reference run used Python 3.12.10, XGBoost 3.5.0 and took 44.52 seconds including 12.21 seconds for selection and preparation.
