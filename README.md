# Financial Volatility Forecasting & Market Risk Engine

**Research question.** Do Random Forest or XGBoost achieve lower mean QLIKE than GARCH(1,1) on the same rolling five-session forecasts? HV20 and EWMA are additional benchmarks. A negative result is informative.

**Milestone 2 of 9** covers data validation, stationarity and volatility clustering. On 757 pre-2020 observations, the lag-one correlation is −0.036 for signed returns and +0.274 for absolute returns. The model comparison is pending.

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
