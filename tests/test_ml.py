"""Offline checks for development-only tuning and monthly forecasts."""

import json
import tomllib
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from volatility.data import Snapshot, log_returns
from volatility.features import predictors, targets
from volatility.losses import FLOOR, positive, qlike
from volatility.ml import fit_block, grid, save_ml, select, walk_forward


@pytest.fixture
def config() -> dict:
    """Reduce only the tree counts and worker count for synthetic tests."""
    settings = tomllib.loads(Path("config.toml").read_text(encoding="utf-8"))
    for name in ("rf", "xgb"):
        settings["ml"][name]["n_estimators"] = 3
    settings["ml"]["threads"] = 1
    return settings


@pytest.fixture
def prices() -> pd.Series:
    """Include three validation folds and two complete monthly refit dates."""
    dates = pd.bdate_range("2018-03-01", "2020-02-20")
    shocks = np.random.default_rng(42).normal(0, 0.01, len(dates))
    return pd.Series(100 * np.exp(shocks.cumsum()), index=dates)


def design(prices: pd.Series, config: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Align the rolling predictors with all labels including the live tail."""
    r = log_returns(prices)
    x = predictors(r, **config["features"])
    return x, targets(r).loc[x.index]


def test_qlike_and_floor() -> None:
    """Check normalized QLIKE, zero handling and shape validation."""
    v = np.array([0.0, 1e-4, 2e-4])
    np.testing.assert_array_equal(qlike(v, v), np.zeros(3))
    assert qlike(v, v / 2)[1] == pytest.approx(1 - np.log(2))
    np.testing.assert_array_equal(
        positive(np.array([-1.0, 0.0, 1.0])), [FLOOR, FLOOR, 1]
    )
    with pytest.raises(ValueError, match="finite"):
        positive(np.array([np.nan, np.inf]))
    with pytest.raises(ValueError, match="shapes"):
        qlike(v, v[:1])


def test_selection_cannot_see_holdout(prices: pd.Series, config: dict) -> None:
    """Every candidate loss must match a run that never sees 2020."""
    validation = config["validation"]

    def tune(series: pd.Series) -> dict:
        return select(*design(series, config), validation["boundaries"], config["ml"])

    full = tune(prices)
    past = tune(prices.loc[:"2019-12-31"])
    assert full["selected"] == past["selected"]
    for name, trials in full["trials"].items():
        assert len(trials) == 4
        for row, other in zip(trials, past["trials"][name], strict=True):
            folds = row["folds"]
            assert len(folds) == 3
            assert row["qlike"] == other["qlike"]
            assert row["qlike"] == pytest.approx(
                np.average([f["qlike"] for f in folds], weights=[f["n"] for f in folds])
            )
        assert full["selected"][name] == min(trials, key=lambda t: t["qlike"])["params"]


def test_forecast_invariance(prices: pd.Series, config: dict) -> None:
    """Alter or delete all prices beyond a mid-month close after the second fit."""
    t = pd.Timestamp("2020-02-10")
    chosen = {name: grid(name, config["ml"])[0] for name in ("rf", "xgb")}

    def run(series: pd.Series) -> pd.DataFrame:
        return walk_forward(*design(series, config), "2020-01-02", chosen)[0]

    reference = run(prices)
    changed = prices.copy()
    mask = prices.index > t
    changed.loc[mask] *= np.linspace(1.3, 1.8, mask.sum())
    for alternative in (changed, prices.loc[:t]):
        pd.testing.assert_frame_equal(
            reference.loc[:t], run(alternative).loc[:t], check_exact=True
        )


@pytest.mark.parametrize("name", ["rf", "xgb"])
def test_purge_and_units(name: str, prices: pd.Series, config: dict) -> None:
    """Poison immature labels and use a known constant variance in training."""
    x, y = design(prices, config)
    dates = x.loc["2020-01-02":"2020-01-31"].index
    y["variance"] = np.where(y["label_end"] <= dates[0], 0.0004, np.inf)
    params = grid(name, config["ml"])[0]
    pred, record = fit_block(name, params, x, y, dates)
    np.testing.assert_allclose(pred, 0.0004, rtol=1e-6)
    assert record["floored"] == 0
    y["variance"] = 0.0
    pred, record = fit_block(name, params, x, y, dates)
    assert record["floored"] == len(dates)
    assert (pred == FLOOR).all()


def test_ml_artifacts(prices: pd.Series, config: dict, tmp_path: Path) -> None:
    """Exercise the complete synthetic ML stage without a local market file."""
    snapshot = Snapshot(prices, pd.DatetimeIndex([]), "synthetic")
    report = save_ml(snapshot, tmp_path, config)
    selection = json.loads((tmp_path / "selection.json").read_text())
    journal = json.loads((tmp_path / "refits.json").read_text())["monthly"]
    table = pd.read_csv(
        tmp_path / "forecasts.csv", index_col="origin", parse_dates=True
    )
    assert report["selected"] == selection["selected"]
    assert report["complete_targets"] == len(table) - 5
    assert table.index.equals(prices.loc["2020-01-02":].index)
    assert (table > 0).all().all()
    assert [b["first_origin"] for b in journal] == ["2020-01-02", "2020-02-03"]
    assert all(b["train_last_end"] <= b["first_origin"] for b in journal)
    assert journal[0]["train_n"] < journal[1]["train_n"]
