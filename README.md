# Financial Volatility Forecasting & Market Risk Engine

**Research question.** Do Random Forest or XGBoost achieve lower mean QLIKE than GARCH(1,1) on the same rolling five-session forecasts? HV20 and EWMA are additional benchmarks. A negative result is informative.

**Milestone 3 of 9** covers data validation, statistical diagnostics, predictors and chronological splits. There are 1,733 eligible test origins on the reference snapshot. The model comparison is pending.

## Build the supervised dataset

After installation, run the following command at the repository root.

```powershell
.\.venv\Scripts\python.exe -m volatility.run --data data/raw/SP500.csv --features
```

The CLI prints counts and saves three local files under `artifacts/features/<sha256>/`. The reference run starts on 2017-03-24 after 60 observed returns. The first 59 return dates lack a full window.

- `predictors.csv` contains 35 features indexed by origin. At close t use the decimal return r, its absolute value, square and negative part min(r, 0). Add lags 1, 2, 5, 10 and 20 of the first three quantities. For each trailing window of 5, 10, 20 and 60 sessions ending at t, compute mean squared return, mean absolute return, cumulative log return and downside deviation. The latter is the square root of the mean of min(r, 0)² over **all** sessions in the window. No imputation, scaling, dates or price levels enter the feature matrix.
- `targets.csv` contains the first and last observed target dates and the mean of the next five squared returns, excluding t. This is a noisy proxy for daily variance under a zero-mean assumption. Annualized volatility in percent is `100 * sqrt(252 * v)`. Five-session log-return standard deviation in decimals is `sqrt(5 * v)` assuming uncorrelated increments. The final five feature rows have incomplete targets and remain available for forecasting.
- `calendar.json` records three expanding validation splits and monthly test blocks. Only labels ending on or before the refit close may enter training. All validation labels end before 2020. See the [split audit](docs/experiment.md#03--causal-predictors-and-forward-variance) for exact dates and counts.

## Explore the diagnostics

Run this command from the project root after installation.

```powershell
.\.venv\Scripts\python.exe -m volatility.run --data data/raw/SP500.csv --diagnostics
```

Open the reported folder under `artifacts/diagnostics/<sha256>/`. The two interactive charts work offline and contain daily series. Keep them local.

- `development.json` contains return moments, ADF, KPSS, warnings, autocorrelations and Ljung-Box statistics through December 2019.
- `development.html` compares the daily return series with the first 20 autocorrelations of returns, magnitudes and squares.
- `retrospective.html` shows the entire return history, shading 2020 onward. Exclude this view from model selection.

The [experiment log](docs/experiment.md) gives test specifications, aggregate results and limitations. The independent HV20 reference remains separate.

## Reproduce the audit

Use Python 3.12 from the repository root. Download the [FRED SP500 series](https://fred.stlouisfed.org/series/SP500) supplied by S&P Dow Jones Indices LLC. This price index excludes dividends. Keep the CSV local at `data/raw/SP500.csv`. Preserve existing snapshots and give new downloads a different filename.

On Windows, skip environment creation if the project already has a working Python 3.12 environment.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe scripts/check_data.py
.\.venv\Scripts\python.exe -m volatility.run --data data/raw/SP500.csv
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
```

For the Linux audit and synthetic tests, install just the current dependencies.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -c requirements.lock numpy pandas statsmodels plotly pytest ruff
python -m pytest -q
python -m ruff check .
python -m ruff format --check .
```

The test suite creates temporary CSVs and needs no credentials, network or market data. Installation requires access to the packages. `requirements.txt` lists the full project's direct dependencies. `requirements.lock` records the versions installed on Windows.

## Data contract

The first line must be `observation_date,SP500`. Every record must contain exactly two fields. Dates must be strictly increasing and unique, including rows without a price. Only a blank price or a dot indicates a missing close. Reject non-finite, zero or negative prices. Keep extremes. Never interpolate or forward-fill.

For each **observed** close after the first, compute `r[t] = ln(P[t] / P[t-1])` in decimal units. The timestamp is the later close. Summing these returns gives the log price change over the interval. Use `volatility.data.load_snapshot(path)` and `log_returns(snapshot.prices)` for analysis. The CLI prints a JSON audit without price values.

The audit flags weekdays absent from the source and gaps longer than four calendar days between valid closes. The threshold is configurable in `config.toml`. This screen cannot distinguish every exchange closure from a data outage. Review flags before interpreting horizons as trading sessions.

FRED serves a rolling window. A different SHA-256 triggers a notice in the JSON report and the engine computes fresh counts. Even a change of line endings can alter the digest. The standalone `scripts/check_data.py` needs sufficient history for its HV20 reference. See the [experiment log](docs/experiment.md) for the frozen input fingerprint and checks.
