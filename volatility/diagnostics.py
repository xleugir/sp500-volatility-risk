"""Development-only diagnostics for daily close-to-close log returns."""

import warnings

import numpy as np
import pandas as pd
from statsmodels.stats.diagnostic import acorr_ljungbox
from statsmodels.tsa.stattools import acf, adfuller, kpss

from volatility.data import log_returns


def describe_returns(r: pd.Series) -> dict:
    """Summarize decimal returns with sample SD and Fisher excess kurtosis."""
    return {
        "n": len(r),
        "first": str(r.index[0].date()),
        "last": str(r.index[-1].date()),
        "mean": float(r.mean()),
        "sd": float(r.std(ddof=1)),
        "median": float(r.median()),
        "skewness": float(r.skew()),
        "excess_kurtosis": float(r.kurt()),
        "minimum": float(r.min()),
        "minimum_date": str(r.idxmin().date()),
        "maximum": float(r.max()),
        "maximum_date": str(r.idxmax().date()),
    }


def stationarity(x: pd.Series, regression: str) -> dict:
    """Compare opposite nulls under the same deterministic specification."""
    with warnings.catch_warnings(record=True) as messages:
        warnings.simplefilter("always")
        a = adfuller(x, regression=regression, autolag="AIC", result_object=False)
        k = kpss(x, regression=regression, nlags="auto", result_object=False)
    return {
        "n": len(x),
        "regression": regression,
        "adf": {
            "stat": float(a[0]),
            "p": float(a[1]),
            "lags": int(a[2]),
            "nobs": int(a[3]),
        },
        "kpss": {"stat": float(k[0]), "table_p": float(k[1]), "bandwidth": int(k[2])},
        "warnings": [" ".join(str(w.message).split()) for w in messages],
    }


def dependence(x: pd.Series, lags: list[int]) -> dict:
    """Keep ACF from lag one onward and joint Ljung-Box tests through each lag."""
    if x.nunique() < 2:
        raise ValueError("Dependence requires a non-constant series")
    rho = acf(x, nlags=max(lags), adjusted=False, fft=False)
    tests = acorr_ljungbox(x, lags=lags, model_df=0, return_df=True)
    return {
        "acf": rho[1:].tolist(),
        "ljung_box": [
            {
                "lag": lag,
                "acf": float(rho[lag]),
                "q": float(tests.at[lag, "lb_stat"]),
                "p": float(tests.at[lag, "lb_pvalue"]),
            }
            for lag in lags
        ],
    }


def diagnose(prices: pd.Series, cutoff: str, lags: list[int]) -> dict:
    """Split before any transformation so later closes cannot affect inference."""
    dev = prices.loc[prices.index < pd.Timestamp(cutoff)]
    if not lags or min(lags) < 1 or len(dev) - 1 <= max(lags):
        raise ValueError("Need positive lags below the development return count")
    r = log_returns(dev)
    series = {"returns": r, "absolute": r.abs(), "squared": r.pow(2)}
    correlations = {key: dependence(x, lags) for key, x in series.items()}
    return {
        "cutoff_exclusive": cutoff,
        "first_close": str(dev.index[0].date()),
        "summary": describe_returns(r),
        "stationarity": {
            "log_price": stationarity(np.log(dev), "ct"),
            "returns": stationarity(r, "c"),
        },
        "dependence": correlations,
    }
