"""Offline checks for the exploratory Gamma experiment."""

import json
import tomllib
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import mean_gamma_deviance

from volatility.data import Snapshot, log_returns
from volatility.evaluation import SOURCES
from volatility.features import predictors, targets
from volatility.gamma import candidates, run_gamma, tune
from volatility.losses import qlike
from volatility.ml import fit_block, walk_forward


def test_gamma_deviance() -> None:
    """Check the loss identity on positive variances above the floor."""
    y = np.array([0.001, 0.0003, 0.00001])
    pred = y[::-1]
    assert mean_gamma_deviance(y, pred) == pytest.approx(2 * qlike(y, pred).mean())


@pytest.fixture
def config() -> dict:
    """Reduce only the synthetic run's compute budget."""
    cfg = tomllib.loads(Path("config.toml").read_text())
    assert len(candidates(cfg)) == 8
    cfg["gamma"]["candidates"] = cfg["gamma"]["candidates"][:2]
    for row in cfg["gamma"]["candidates"]:
        row[0] = 3
    cfg["ml"]["threads"] = 1
    cfg["evaluation"]["replications"] = 100
    return cfg


@pytest.fixture
def prices() -> pd.Series:
    """Generate an independent synthetic price history."""
    dates = pd.bdate_range("2018-01-01", "2020-02-28")
    shocks = np.random.default_rng(42).normal(0, 0.01, len(dates))
    return pd.Series(np.exp(shocks.cumsum()), index=dates)


def test_no_future_access(config: dict, prices: pd.Series) -> None:
    """Shock every future price and check selection and forecasts through t."""
    t = pd.Timestamp("2020-02-10")
    changed = prices.copy()
    changed.loc[changed.index > t] *= np.arange(2, 2 + (changed.index > t).sum())
    results = []
    for history in (prices, changed, prices.loc[:"2019"]):
        r = log_returns(history)
        x = predictors(r, **config["features"])
        labels = targets(r).loc[x.index]
        search = tune(x, labels, config)
        losses = [trial["qlike"] for trial in search["trials"].values()]
        results.append((search["winner"], losses))
        if history.index[-1] < t:
            continue
        table, _ = walk_forward(x, labels, "2020-01-02", {"xgb": search["selected"]})
        if history is prices:
            initial = table.loc[:t]
        else:
            pd.testing.assert_frame_equal(initial, table.loc[:t], check_exact=True)
    assert results[0] == results[1] == results[2]
    labels.iloc[0, labels.columns.get_loc("variance")] = 0
    with pytest.raises(ValueError, match="strictly positive"):
        fit_block("xgb", search["selected"], x, labels, x.index[-1:])


def test_gamma_pipeline(tmp_path: Path, config: dict, prices: pd.Series) -> None:
    """Keep inputs unchanged, score common dates and retain the live tail."""
    idx = prices.loc["2020-01-02":].index
    inputs = {}
    for source, names in SOURCES.items():
        folder = tmp_path / source / "synthetic"
        folder.mkdir(parents=True)
        (folder / "summary.json").write_text(
            json.dumps({"sha256": "synthetic", "status": "complete"})
        )
        path = folder / "forecasts.csv"
        pd.DataFrame(1e-4, index=idx, columns=names).to_csv(path, index_label="origin")
        inputs[path] = path.read_bytes()
    report = run_gamma(
        Snapshot(prices, pd.DatetimeIndex([]), "synthetic"), tmp_path, config
    )
    folder = tmp_path / "gamma" / "synthetic"
    comparison = json.loads((folder / "comparison.json").read_text())
    assert comparison["scored"] == len(idx) - 5
    assert len(comparison["scores"]["all"]) == 6
    assert report["refits"] == 2 and report["origins"] == len(idx)
    assert report["min_raw"] > 0 and report["floored"] == 0
    assert all(path.read_bytes() == data for path, data in inputs.items())
