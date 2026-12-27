"""Keep close-time predictors separate from forward-looking labels."""

import numpy as np
import pandas as pd


def predictors(r: pd.Series, lags: list[int], windows: list[int]) -> pd.DataFrame:
    """Return one complete row per observed close after the initial warm-up."""
    if not lags or not windows or min(*lags, *windows) < 1:
        raise ValueError("Lags and windows must be positive")
    if (
        not r.index.is_unique
        or not r.index.is_monotonic_increasing
        or not np.isfinite(r).all()
    ):
        raise ValueError("Expected finite returns in strictly increasing order")
    negative = r.clip(upper=0)
    base = {"return": r, "absolute": r.abs(), "squared": r.pow(2)}
    columns = {**base, "negative": negative}
    for lag in lags:
        for name, series in base.items():
            columns[f"{name}_lag_{lag}"] = series.shift(lag)
    for w in windows:
        columns[f"variance_{w}"] = base["squared"].rolling(w).mean()
        columns[f"mean_absolute_{w}"] = base["absolute"].rolling(w).mean()
        columns[f"cumulative_{w}"] = r.rolling(w).sum()
        columns[f"downside_{w}"] = np.sqrt(negative.pow(2).rolling(w).mean())
    warmup = max(max(lags), max(windows) - 1)
    frame = pd.DataFrame(columns).iloc[warmup:].rename_axis("origin")
    if frame.empty or not np.isfinite(frame.to_numpy()).all():
        raise ValueError("Insufficient history or non-finite predictors")
    return frame


def targets(r: pd.Series) -> pd.DataFrame:
    """Date the next five observed squared returns at today's close."""
    dates = r.index.to_series()
    return pd.DataFrame(
        {
            "label_start": dates.shift(-1),
            "label_end": dates.shift(-5),
            "variance": r.pow(2).rolling(5, min_periods=5).mean().shift(-5),
        }
    ).rename_axis("origin")
