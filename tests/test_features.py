"""Check chronology with explicit examples and interventions on future prices."""

import json
import tomllib
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from volatility.data import Snapshot, log_returns
from volatility.features import predictors, targets
from volatility.validation import (
    monthly_origins,
    prepare,
    training_origins,
    validation_folds,
)


@pytest.fixture
def config() -> dict:
    """Use production settings with synthetic market data."""
    return tomllib.loads(Path("config.toml").read_text(encoding="utf-8"))


@pytest.fixture
def prices() -> pd.Series:
    """Create reproducible closes across the validation and test boundaries."""
    dates = pd.bdate_range("2018-01-01", "2020-03-02")
    shocks = np.random.default_rng(42).normal(0, 0.01, len(dates))
    return pd.Series(100 * np.exp(shocks.cumsum()), index=dates)


def test_next_five_observed_sessions() -> None:
    """Skip a weekend and a holiday, exclude today's large return."""
    dates = pd.to_datetime(
        [
            "2024-01-12",
            "2024-01-16",
            "2024-01-17",
            "2024-01-18",
            "2024-01-19",
            "2024-01-22",
            "2024-01-23",
        ]
    )
    labels = targets(pd.Series([99, -1, 2, -3, 4, -5, 6], index=dates) / 100)
    assert labels.iloc[0]["label_start"] == dates[1]
    assert labels.iloc[0]["label_end"] == dates[5]
    assert labels.iloc[0]["variance"] == pytest.approx(11 / 10000)
    assert labels.iloc[1]["variance"] == pytest.approx(18 / 10000)
    assert labels["variance"].isna().tolist() == [False, False] + [True] * 5
    assert labels["label_end"].isna().equals(labels["variance"].isna())


def test_predictors_by_hand() -> None:
    """Use all observations in the downside denominator and include today."""
    r = pd.Series(
        [0.03, -0.02, 0.01, -0.04], index=pd.bdate_range("2019-01-01", periods=4)
    )
    x = predictors(r, [1, 2], [3])
    assert x.index.equals(r.index[2:])
    assert x.iloc[0]["negative"] == 0
    row = x.iloc[-1]
    expected = {
        "return": -0.04,
        "negative": -0.04,
        "absolute": 0.04,
        "squared": 0.0016,
        "return_lag_1": 0.01,
        "return_lag_2": -0.02,
        "absolute_lag_2": 0.02,
        "squared_lag_2": 0.0004,
        "variance_3": 0.0021 / 3,
        "mean_absolute_3": 0.07 / 3,
        "cumulative_3": -0.05,
        "downside_3": np.sqrt(0.002 / 3),
    }
    for key, value in expected.items():
        assert row[key] == pytest.approx(value)
    with pytest.raises(ValueError, match="positive"):
        predictors(r, [-1], [3])


def test_live_row_and_future_invariance(prices: pd.Series, config: dict) -> None:
    """The forward target changes while all predictors and eligible labels stay fixed."""
    t = prices.index[-30]
    changed = prices.copy()
    changed.loc[changed.index > t] *= np.linspace(2, 3, 29)
    r = log_returns(prices)
    x = predictors(r, **config["features"])
    assert x.shape == (len(r) - 59, 35)
    assert x.index[-1] == prices.index[-1]
    for alternative in (changed, prices.loc[:t]):
        other = predictors(log_returns(alternative), **config["features"])
        pd.testing.assert_frame_equal(x.loc[:t], other.loc[:t])
    labels = targets(r).loc[x.index]
    altered = targets(log_returns(changed)).loc[x.index]
    train = training_origins(labels, t)
    pd.testing.assert_frame_equal(labels.loc[train], altered.loc[train])
    assert labels.at[t, "variance"] != altered.at[t, "variance"]


def test_purge_at_close(prices: pd.Series) -> None:
    """At close t the label originating five sessions earlier has just matured."""
    labels = targets(log_returns(prices))
    t = labels.index[10]
    train = training_origins(labels, t)
    assert train.equals(labels.index[:6])
    assert labels.loc[train, "label_end"].max() == t
    assert labels.iloc[6]["label_end"] > t


def test_calendar_and_local_files(
    prices: pd.Series, config: dict, tmp_path: Path
) -> None:
    """Cover every eligible origin once and retain the incomplete final month."""
    sample = Snapshot(prices, pd.DatetimeIndex([]), "synthetic")
    spec = config["validation"]
    report = prepare(sample, tmp_path, config["features"], spec)
    calendar = json.loads((tmp_path / "calendar.json").read_text())
    x = pd.read_csv(tmp_path / "predictors.csv", index_col=0, parse_dates=True)
    labels = pd.read_csv(tmp_path / "targets.csv", index_col=0, parse_dates=[0, 1, 2])
    assert labels.index.equals(x.index)
    assert set(labels.columns).isdisjoint(x.columns)
    assert report["rows"] - report["complete"] == 5
    assert report["test_origins"] - report["test_complete"] == 5
    folds = validation_folds(labels, spec["boundaries"])
    combined = folds[0].append(folds[1:])
    expected = labels.index[
        (labels.index.year == 2019) & (labels["label_end"] < "2020-01-01")
    ]
    assert combined.equals(expected)
    sizes = [len(training_origins(labels, f[0])) for f in folds]
    assert sizes[0] < sizes[1] < sizes[2]
    blocks = monthly_origins(x.index, spec["test_start"])
    assert blocks[0].append(blocks[1:]).equals(x.loc["2020-01-02":].index)
    assert len(blocks) == 3
    assert calendar["monthly"][-1]["complete"] == 0
    for split in calendar["validation"] + calendar["monthly"]:
        assert split["train_last_end"] == split["first_origin"]
        assert split["purged"] == 4
