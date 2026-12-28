"""Synthetic risk checks independent of private data."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from volatility.data import Snapshot
from volatility.evaluation import SOURCES
from volatility.risk import backtest, drawdown, independence, run_risk, thresholds


def test_normal_units() -> None:
    """One log percentage point of five-session standard deviation."""
    var, es = thresholds(np.array([0.01**2 / 5]), 0.95)
    assert var[0] == pytest.approx(1.644853627)
    assert es[0] == pytest.approx(2.062712808)
    assert (es >= var).all()
    with pytest.raises(ValueError):
        thresholds(np.array([np.nan]), 0.99)


@pytest.mark.parametrize("hit", [False, True])
def test_boundary(hit: bool) -> None:
    """Equal losses are not violations and both likelihood boundaries are finite."""
    v = np.ones(10)
    r = backtest(v + int(hit), v, 2 * v, 0.95)
    assert r["violations"] == 10 * int(hit)
    assert r["kupiec_lr"] == pytest.approx(-20 * np.log(0.05 if hit else 0.95))
    assert r["independence"]["p"] is None
    assert r["es_on_hits"] == (2 if hit else None)
    assert r["loss_on_hits"] == (2 if hit else None)
    assert r["ci95"][int(hit)] == int(hit)


def test_tail_severity() -> None:
    """Average residual uses every observation, severity uses only breaches."""
    row = backtest(
        np.array([0.0, 2.0, 4.0]), np.ones(3), np.array([5.0, 2.0, 3.0]), 0.95
    )
    assert row["loss_on_hits"] == 3
    assert row["es_on_hits"] == 2.5
    assert row["es_residual"] == pytest.approx((7 - 4 / 0.05) / 3)


def test_markov() -> None:
    """Alternation is perfectly predictable given the previous indicator."""
    result = independence(np.array([0, 1] * 12 + [0]))
    assert result["transitions"] == [0, 12, 12, 0]
    assert result["lr"] == pytest.approx(48 * np.log(2))
    assert result["status"] == "ok"
    assert independence(np.array([0, 1, 0]))["status"] == "sparse"


def test_recovery() -> None:
    """The first return to the previous high ends the episode."""
    prices = pd.Series(
        [100, 120, 90, 100, 120, 130], index=pd.date_range("2020-01-01", periods=6)
    )
    path, stats = drawdown(prices)
    assert stats == {
        "minimum": -0.25,
        "peak": "2020-01-02",
        "trough": "2020-01-03",
        "recovery": "2020-01-05",
    }
    assert path.iloc[-1] == 0
    assert drawdown(prices.iloc[:4])[1]["recovery"] is None


def test_calendar(tmp_path: Path) -> None:
    """Verify loss sign, exposure dates, five offsets, reset and incomplete tail."""
    idx = pd.bdate_range("2020-01-01", periods=24)
    prices = pd.Series([200.0, *np.exp(-np.arange(23) * 0.01) * 100], index=idx)
    for source, names in SOURCES.items():
        folder = tmp_path / source / "demo"
        folder.mkdir(parents=True)
        (folder / "summary.json").write_text(
            json.dumps({"sha256": "demo", "status": "complete"})
        )
        pd.DataFrame(1e-4, index=idx[1:], columns=names).to_csv(
            folder / "forecasts.csv", index_label="origin"
        )
    snap = Snapshot(prices, pd.DatetimeIndex([]), "demo")
    result = run_risk(snap, tmp_path, "2020-01-02", [0.95, 0.99])
    assert len(result["results"]) == 10
    assert result["drawdowns"]["test"]["peak"] == "2020-01-02"
    assert result["drawdowns"]["full"]["peak"] == "2020-01-01"
    row = result["results"][0]
    assert [s["n"] for s in row["offsets"]] == [4, 4, 4, 3, 3]
    assert row["daily_hits"] == 18
    assert result["results"][1]["daily_hits"] == 0
    output = tmp_path / "risk" / "demo"
    daily = pd.read_csv(output / "daily.csv").iloc[:23]
    np.testing.assert_allclose(daily.loss.iloc[:-5], 5)
    assert daily.hit.iloc[-5:].isna().all()
    assert daily["var"].notna().all()
    assert "Unrecovered" in (output / "results.md").read_text(encoding="utf-8")
