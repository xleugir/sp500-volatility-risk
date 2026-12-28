# Financial Volatility Forecasting & Market Risk Engine

An offline Python 3.12 study of S&P 500 variance forecasts and five-session downside risk. The pipeline uses daily closing prices, expanding training windows and a common forecast calendar. A local Streamlit dashboard reads the resulting files.

## Do tree models outperform GARCH?

**Neither tree model achieved lower mean QLIKE than GARCH(1,1).** All five models supplied 1,738 forecasts with zero missing. The final five targets are incomplete. Scores below use the same 1,733 rolling origins from 2020-01-02 through 2026-11-23. MAE and RMSE are in annualized volatility percentage points. Lower is better.

| Model | Mean QLIKE | MAE | RMSE |
| --- | ---: | ---: | ---: |
| GARCH | 0.448011 | 5.9520 | 9.2816 |
| EWMA | 0.502564 | 6.5167 | 10.5483 |
| HV20 | 0.546037 | 6.4192 | 10.7786 |
| Random Forest | 0.571369 | 6.2706 | 11.4994 |
| XGBoost | 2,947,199.723193 | 6.8159 | 12.4346 |

GARCH reduced mean QLIKE by 17.95% relative to HV20. Random Forest minus GARCH averaged +0.123358. Its descriptive 95% paired circular bootstrap interval with 20-session blocks spans zero [−0.017408, 0.351491]. The sample ranking alone leaves substantial uncertainty. On 185 origins with historically high HV20, Random Forest lost considerably more than GARCH. Outside that regime their mean QLIKE values were close (0.458369 and 0.452987).

**Numerical limitation.** The 18 negative XGBoost predictions corrected to the predeclared 1e-12 floor account for 99.99998% of its total QLIKE. This result is highly sensitive to the floor and the unconstrained regression objective. All dates remain included.

**Exploratory extension.** The separate [exploratory XGBoost Gamma study](docs/gamma.md) eliminated floor corrections and achieved QLIKE 0.588408 versus 0.448011 for GARCH. The original evaluation above remains unchanged. With local baseline and ML forecasts available, run `.\.venv\Scripts\python.exe -m volatility.run --data data/raw/SP500.csv --gamma`.

[Forecast tables](docs/results.md) · [Risk backtests](docs/risk.md) · [Experiment log](docs/experiment.md) · [Windows guide in French](DEMARRAGE.md)

## Reproduction

Use Python 3.12 from the repository root. Download the [FRED SP500 series](https://fred.stlouisfed.org/series/SP500) supplied by S&P Dow Jones Indices LLC. This price index excludes dividends. Keep the CSV local at `data/raw/SP500.csv`. Preserve existing snapshots and give new downloads a different filename.

On Windows, skip environment creation if the project already has a working Python 3.12 environment.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
.\.venv\Scripts\python.exe -m pip check
```

### Verify without market data

```powershell
.\.venv\Scripts\python.exe -m volatility.run --mode smoke
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
```

Smoke mode generates a deterministic synthetic CSV, uses smaller tree ensembles and fewer bootstrap draws, and exercises the full core pipeline through risk reporting. All of its files stay under `artifacts/smoke/`, outside the dashboard's snapshot list. Never interpret these outputs as evidence about the market.

### Rebuild from a local snapshot

```powershell
.\.venv\Scripts\python.exe scripts/check_data.py
.\.venv\Scripts\python.exe -m volatility.run --data data/raw/SP500.csv --mode full
.\.venv\Scripts\python.exe -m streamlit run app.py
```

The full run writes diagnostics, features, training calendars, five forecast streams, evaluation and risk outputs. Add `--gamma` to the full command for the separate exploratory comparison. Rerunning a stage replaces its local outputs for that digest. After changing model settings, rerun the full pipeline before opening the dashboard.

The reference rerun reproduced the published tables. Parallel Random Forest predictions can differ in the last floating-point digits. Use numerical tolerances for derived files and an exact digest for the input CSV. See the [reproduction audit](docs/experiment.md#09--reproduction-audit).

The reference snapshot contains 2,496 observed closes from 2016-12-27 through 2026-12-01, 95 missing prices and 2,495 returns. Download date unknown. The SHA-256 digest is `6eda7bffade20c0bbebc057deda82b1ae29c00778eeeca6035907907f85d34a2`. FRED's rolling window limits exact replication without the original file. The raw data and daily outputs are excluded from Git.

### Linux and continuous integration

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -c requirements.lock -r requirements.txt
python -m pip check
python -m volatility.run --mode smoke
python -m pytest -q
python -m ruff check .
python -m ruff format --check .
```

The test suite creates temporary CSVs and needs no credentials, network or market data. Installation requires access to the packages. `requirements.txt` lists the full project's direct dependencies. `requirements.lock` records the versions installed on Windows.

## Local dashboard

Open [the local dashboard](http://127.0.0.1:8501) and stop the server with Ctrl+C in its terminal. The project configuration binds Streamlit to loopback. Keep the CSV, daily results and server private. The app reads local artifacts without fitting models. File modification times invalidate cached data on rerun. When several snapshots are available, select the matching SHA-256.

| View | What to explore |
| --- | --- |
| Forecasts | Filter dates and regimes, inspect one model and compare all five over identical completed targets. Paired bootstrap intervals always cover the full evaluation period. |
| Market risk | Switch confidence level and starting offset. Inspect breaches, coverage, independence and severity. The daily monitoring count uses overlapping windows. |
| Drawdown | Compare full price history with the running high reset at the start of the test. |
| Latest close | Inspect the five-session estimates at the final local close. This origin has no realized target. |

The original XGBoost series retains its floor corrections. The separate Gamma experiment remains outside the five-model dashboard. Filters apply to the current view. Charts use the forecast origin on the horizontal axis except for drawdown, which uses observation dates.

## Five-session risk

The [risk report](docs/risk.md) covers the original five models. GARCH breached its normal VaR 18 times at 95% and 4 times at 99% across 347 non-overlapping windows. Its 99% count ranges from 4 to 8 across starting offsets. The small number of hits limits inference. The index's deepest decline was 33.92% from 2020-02-19 to 2020-03-23, with recovery on 2020-08-18.

After generating the baseline and ML forecasts for the same CSV, run the following command. No refit or network access is needed for this step.

```powershell
.\.venv\Scripts\python.exe -m volatility.run --data data/raw/SP500.csv --risk
```

In `artifacts/risk/<sha256>/`, `daily.csv` stores log percentage losses, normal VaR, ES and hit indicators by origin, model and confidence level. The last five losses and hit indicators are unavailable. `drawdowns.csv` holds signed decimal drawdowns. `summary.json` contains all five offsets separately and `results.md` is the generated aggregate report. Only use completed runs with a matching snapshot.

The long-index loss is the negative sum of the next five log returns. The normal approximation assumes zero conditional mean and uncorrelated increments. Heavy tails and dependence can distort both VaR and expected shortfall. Assess severity separately from breach frequency. At 99%, only 3.47 breaches are expected on the primary calendar. A non-rejection gives weak evidence with so few tail events.

## Walk-forward design and limitations

All predictors end at the forecast close. The variance target starts one session later. Three expanding folds in 2019 select hyperparameters before the first test close on 2020-01-02. At each monthly refit, supervised training requires `label_end <= refit_close`. Daily features and volatility states update between fits. Later training sets can include earlier test outcomes once observed.

Five close-to-close squared returns give a noisy proxy for latent variance. Adjacent targets share four returns. The paired bootstrap resamples consecutive differences in losses, with 2,000 circular draws and a primary block length of 20 sessions. Sensitivities use 5 and 60 sessions and a separate every-fifth-origin comparison. Regime results are descriptive. A single price index and a short validation period limit generalization. The Gamma experiment was motivated by observed test errors and needs fresh data for confirmation.

## Data contract

The first line must be `observation_date,SP500`. Every record must contain exactly two fields. Dates must be strictly increasing and unique, including rows without a price. Only a blank price or a dot indicates a missing close. Reject non-finite, zero or negative prices. Keep extremes. Never interpolate or forward-fill.

For each **observed** close after the first, compute `r[t] = ln(P[t] / P[t-1])` in decimal units. The timestamp is the later close. Summing these returns gives the log price change over the interval. Use `volatility.data.load_snapshot(path)` and `log_returns(snapshot.prices)` for analysis. The CLI prints a JSON audit without price values.

The audit flags weekdays absent from the source and gaps longer than four calendar days between valid closes. The threshold is configurable in `config.toml`. This screen cannot distinguish every exchange closure from a data outage. Review flags before interpreting horizons as trading sessions.

FRED serves a rolling window. A different SHA-256 triggers a notice in the JSON report and the engine computes fresh counts. Even a change of line endings can alter the digest. The standalone `scripts/check_data.py` needs sufficient history for its HV20 reference. See the [experiment log](docs/experiment.md) for the frozen input fingerprint and checks.

## Individual pipeline stages

### Diagnostics

Run this command from the project root after installation.

```powershell
.\.venv\Scripts\python.exe -m volatility.run --data data/raw/SP500.csv --diagnostics
```

Open the reported folder under `artifacts/diagnostics/<sha256>/`. The two interactive charts work offline and contain daily series. Keep them local.

- `development.json` contains return moments, ADF, KPSS, warnings, autocorrelations and Ljung-Box statistics through December 2019.
- `development.html` compares the daily return series with the first 20 autocorrelations of returns, magnitudes and squares.
- `retrospective.html` shows the entire return history, shading 2020 onward. Exclude this view from model selection.

The [experiment log](docs/experiment.md) gives test specifications, aggregate results and limitations. The independent HV20 reference remains separate.

### Predictors and targets

After installation, run the following command at the repository root.

```powershell
.\.venv\Scripts\python.exe -m volatility.run --data data/raw/SP500.csv --features
```

The CLI prints counts and saves three local files under `artifacts/features/<sha256>/`. The reference run starts on 2017-03-24 after 60 observed returns. The first 59 return dates lack a full window.

- `predictors.csv` contains 35 features indexed by origin. At close t use the decimal return r, its absolute value, square and negative part min(r, 0). Add lags 1, 2, 5, 10 and 20 of the first three quantities. For each trailing window of 5, 10, 20 and 60 sessions ending at t, compute mean squared return, mean absolute return, cumulative log return and downside deviation. The latter is the square root of the mean of min(r, 0)² over **all** sessions in the window. No imputation, scaling, dates or price levels enter the feature matrix.
- `targets.csv` contains the first and last observed target dates and the mean of the next five squared returns, excluding t. This is a noisy proxy for daily variance under a zero-mean assumption. Annualized volatility in percent is `100 * sqrt(252 * v)`. Five-session log-return standard deviation in decimals is `sqrt(5 * v)` assuming uncorrelated increments. The final five feature rows have incomplete targets and remain available for forecasting.
- `calendar.json` records three expanding validation splits and monthly test blocks. Only labels ending on or before the refit close may enter training. All validation labels end before 2020. See the [split audit](docs/experiment.md#03--causal-predictors-and-forward-variance) for exact dates and counts.

### Statistical benchmarks

After installation, run the following command at the repository root.

```powershell
.\.venv\Scripts\python.exe -m volatility.run --data data/raw/SP500.csv --baselines
```

The output directory is `artifacts/baselines/<sha256>/`. Check that `summary.json` reports `complete` before using `forecasts.csv`. A failed rerun marks the summary incomplete and an earlier CSV may remain. The CSV stores one row per closing date, with three forecasts of **average daily variance in decimal units over the next five sessions**. The latest annualized percentages are unscored estimates. Keep all daily outputs local.

| Model | After each close |
| --- | --- |
| HV20 | Average the last 20 squared log returns including today, without demeaning. |
| EWMA | Seed with the first 20 squared returns averaged once. Starting at return 21, retain 94% of the previous variance and add 6% of today's square. Expected variance is flat across horizons. |
| GARCH(1,1) | Estimate a zero-mean Gaussian model on 100 times decimal returns through the first observed close each month. Filter daily with the same parameters for the rest of the month. Average five analytical variance forecasts and divide by 10,000. |

The GARCH likelihood uses observed returns directly, so it requires no forward labels. The [experiment log](docs/experiment.md) documents the recurrence, convergence checks and numerical comparisons. The fit journal `fits.json` records every attempt and warning. No fallback model is used.

### Tree models

After installation, run the following command from the project root.

```powershell
.\.venv\Scripts\python.exe -m volatility.run --data data/raw/SP500.csv --ml
```

Both regressors use the same 35 close-time predictors and squared-error training loss. Fit on 10,000 times average daily variance (squared percentage points) and convert predictions back to decimal variance. This fixed unit change keeps the regression target on a convenient numerical scale. No fitted transformations or early stopping are used.

Each candidate is fitted once at the start of each of three expanding validation folds. Pool the 247 per-origin QLIKE losses, giving each date equal weight. For actual variance v and prediction p, set u = max(v, 1e-12) / max(p, 1e-12) and compute u − log(u) − 1. Minimize the mean within each model family. Exact ties favor the first configuration in TOML order. Reject non-finite inputs and count any predictions raised to the floor.

The [experiment log](docs/experiment.md) reports all eight candidates. The following files stay under `artifacts/ml/<sha256>/`.

- `selection.json` records folds, settings, versions, timings and winners before test prediction begins.
- `refits.json` records the training boundary, duration and corrections for each model and month. New labels enter training only once their last return has been observed. Model settings stay fixed while fitted trees change monthly.
- `forecasts.csv` contains decimal daily variances indexed by origin. Every row uses its own close-time predictors. No target is needed to predict a new row.
- `summary.json` must show `complete` before using any outputs. The latest annualized estimates have no complete forward target yet.

### Evaluation

After installation, run the three commands below from the repository root. If both forecast runs are already complete for the same snapshot and configuration, only the last command is needed.

```powershell
.\.venv\Scripts\python.exe -m volatility.run --data data/raw/SP500.csv --baselines
.\.venv\Scripts\python.exe -m volatility.run --data data/raw/SP500.csv --ml
.\.venv\Scripts\python.exe -m volatility.run --data data/raw/SP500.csv --evaluate
```

The evaluation checks both run statuses, source digests, exact dates and positive finite predictions. It stops on a mismatch. The local folder `artifacts/evaluation/<sha256>/` contains daily errors and forecasts in `daily.csv` (individual QLIKE losses and inputs), aggregate metrics in `summary.json` and the generated `results.md`. Only [aggregate tables](docs/results.md) are published. See the [experiment log](docs/experiment.md) for limitations, stress definitions and checks.
