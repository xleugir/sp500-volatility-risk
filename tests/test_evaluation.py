"""Synthetic tests for common calendars, scaling and paired uncertainty."""

import json
import tomllib
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from volatility.data import Snapshot
from volatility.evaluation import (
    MODELS,
    SOURCES,
    circular_interval,
    evaluate,
    floor_impact,
    load_forecasts,
    regimes,
    relative_gain,
    scores,
    stress_threshold,
)
from volatility.losses import qlike


def test_metrics_by_hand() -> None:
    """Annualized actuals of 10 and 30 points versus two 20-point forecasts."""
    actual = pd.Series([0.1**2, 0.3**2]) / 252
    pred = pd.DataFrame({name: [0.2**2 / 252] * 2 for name in MODELS})
    losses = pred.apply(lambda col: qlike(actual.to_numpy(), col.to_numpy()))
    row = scores(actual, pred, losses)["GARCH"]
    assert row["mae"] == pytest.approx(10)
    assert row["rmse"] == pytest.approx(10)
    assert row["under_count"] == 1
    assert row["mean_shortfall_pp"] == pytest.approx(10)
    assert row["qlike"] == pytest.approx((0.25 + 2.25 - np.log(0.25 * 2.25) - 2) / 2)
    assert relative_gain(3, 4) == 25
    assert relative_gain(1, 0) is None
    impact = floor_impact(pd.Series([1e-12, 0.2]), pd.Series([90.0, 10.0]))
    assert impact == {"count": 1, "loss_share_pct": 90.0, "mean_contribution": 45.0}


def test_circular_partial_block() -> None:
    """Check wraparound and truncation with a separate scalar implementation."""
    delta = np.array([-2.0, 1.0, 0.0, 5.0, 4.0])
    rng = np.random.default_rng(42)
    means = []
    for _ in range(203):
        i, j = rng.integers(0, 5, size=2)
        means.append(
            np.mean(
                [
                    delta[i],
                    delta[(i + 1) % 5],
                    delta[(i + 2) % 5],
                    delta[j],
                    delta[(j + 1) % 5],
                ]
            )
        )
    assert circular_interval(delta, 3, 203, 42) == pytest.approx(
        np.percentile(means, [2.5, 97.5])
    )
    assert circular_interval(delta, 5, 100, 42) == pytest.approx([delta.mean()] * 2)


def test_prior_threshold_and_strict_tie() -> None:
    """The first eligible origin needs 20 returns followed by 252 more."""
    dates = pd.bdate_range("2018-01-01", periods=280)
    r = pd.Series(0.01, index=dates)
    t = dates[271]
    threshold = stress_threshold(r, 0.9, 252)
    assert threshold.first_valid_index() == t
    cfg = tomllib.loads(Path("config.toml").read_text())["evaluation"]
    assert t in regimes(r, dates, cfg)["normal"]
    r.loc[t:] = 0.1
    assert stress_threshold(r, 0.9, 252).loc[t] == threshold.loc[t]
    assert t in regimes(r, dates, cfg)["stress"]


@pytest.fixture
def sample(tmp_path: Path) -> Snapshot:
    """Write all five synthetic series on a shared test calendar."""
    dates = pd.bdate_range("2018-01-01", "2020-05-15")
    prices = pd.Series(np.exp(np.arange(len(dates)) * 0.001), index=dates)
    for source, names in SOURCES.items():
        folder = tmp_path / source / "synthetic"
        folder.mkdir(parents=True)
        (folder / "summary.json").write_text(
            json.dumps({"sha256": "synthetic", "status": "complete"})
        )
        table = pd.DataFrame(1e-5, index=prices.loc["2020-01-02":].index, columns=names)
        table.to_csv(folder / "forecasts.csv", index_label="origin")
    return Snapshot(prices, pd.DatetimeIndex([]), "synthetic")


def test_evaluate_all_origins(tmp_path: Path, sample: Snapshot) -> None:
    """No dropping the final scorable origin or pooling non-overlapping offsets."""
    cfg = tomllib.loads(Path("config.toml").read_text())["evaluation"]
    report = evaluate(sample, tmp_path, "2020-01-02", cfg)
    n = len(sample.prices.loc["2020-01-02":]) - 5
    assert report["counts"]["all"] == n
    assert report["counts"]["every_fifth"] == (n + 4) // 5
    assert report["paired"]["rf"]["intervals"]["20"] == [0.0, 0.0]
    assert report["counts"]["covid"] == len(
        sample.prices.loc["2020-02-19":"2020-04-30"]
    )
    output = tmp_path / "evaluation" / "synthetic"
    assert "Random Forest" in (output / "results.md").read_text(encoding="utf-8")
    daily = pd.read_csv(output / "daily.csv")
    assert daily.index[daily.every_fifth].tolist() == list(range(0, n, 5))


@pytest.mark.parametrize(
    "issue", ["duplicate", "missing", "invalid", "incomplete", "digest"]
)
def test_error_on_bad_forecasts(tmp_path: Path, sample: Snapshot, issue: str) -> None:
    """Reject corrupted inputs rather than selecting favorable dates."""
    directory = tmp_path / "ml" / "synthetic"
    path = directory / "forecasts.csv"
    data = pd.read_csv(path)
    if issue == "duplicate":
        data.loc[1, "origin"] = data.loc[0, "origin"]
    elif issue == "missing":
        data = data.iloc[1:]
    elif issue == "invalid":
        data.loc[1, "rf"] = np.inf
    else:
        (directory / "summary.json").write_text(
            json.dumps(
                {
                    "sha256": "other" if issue == "digest" else "synthetic",
                    "status": "complete" if issue == "digest" else "incomplete",
                }
            )
        )
    data.to_csv(path, index=False)
    with pytest.raises(ValueError):
        load_forecasts(tmp_path, "synthetic", sample.prices.loc["2020-01-02":].index)
