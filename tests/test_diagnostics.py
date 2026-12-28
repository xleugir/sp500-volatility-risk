"""Offline checks for inference boundaries, formulas and interactive outputs."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from volatility.charts import development_chart, retrospective_chart, save_diagnostics
from volatility.data import Snapshot, log_returns
from volatility.diagnostics import dependence, describe_returns, diagnose

CUTOFF = "2020-01-01"
LAGS = [5, 10, 20]


@pytest.fixture
def prices() -> pd.Series:
    """A positive random walk crossing the cutoff, including its exact date."""
    days = pd.bdate_range("2019-01-01", "2020-02-28")
    shocks = np.random.default_rng(42).normal(0, 0.01, len(days))
    return pd.Series(100 * np.exp(shocks.cumsum()), index=days)


def test_hand_calculated_acf_and_joint_q() -> None:
    """Centered values (-1, 0, 1, 0) give rho1=0 and rho2=-1/2."""
    result = dependence(pd.Series([0.0, 1.0, 2.0, 1.0]), [1, 2])
    assert result["acf"] == pytest.approx([0.0, -0.5])
    assert result["ljung_box"][1]["q"] == pytest.approx(4 * 6 * 0.25 / 2)


def test_moments() -> None:
    """Check decimal units, sample deviation, skew and excess kurtosis."""
    r = pd.Series(
        [-0.02, -0.01, 0.0, 0.01, 0.02], index=pd.date_range("2019-01-01", periods=5)
    )
    stats = describe_returns(r)
    assert stats["sd"] == pytest.approx(np.sqrt(0.001 / 4))
    assert stats["skewness"] == pytest.approx(0)
    assert stats["excess_kurtosis"] == pytest.approx(-1.2)
    assert stats["maximum_date"] == "2019-01-05"


def test_holdout_invariance(prices: pd.Series) -> None:
    """Changing every later price must leave all development metrics identical."""
    changed = prices.copy()
    changed.loc[CUTOFF:] *= np.linspace(2, 4, len(changed.loc[CUTOFF:]))
    report = diagnose(prices, CUTOFF, LAGS)
    assert diagnose(changed, CUTOFF, LAGS) == report
    assert report["summary"]["last"] == "2019-12-31"
    assert report["stationarity"]["log_price"]["regression"] == "ct"
    assert report["stationarity"]["returns"]["regression"] == "c"
    r = log_returns(prices.loc[:"2019-12-31"])
    for key, x in [("returns", r), ("absolute", r.abs()), ("squared", r.pow(2))]:
        assert report["dependence"][key] == dependence(x, LAGS)


def test_charts_and_report(prices: pd.Series, tmp_path: Path) -> None:
    """Generate self-contained outputs without needing the private input."""
    snapshot = Snapshot(prices, pd.DatetimeIndex([]), "synthetic")
    save_diagnostics(snapshot, tmp_path, CUTOFF, LAGS)
    report = json.loads((tmp_path / "development.json").read_text(encoding="utf-8"))
    assert report["source_sha256"] == "synthetic"
    for name in ["development", "retrospective"]:
        html = (tmp_path / f"{name}.html").read_text(encoding="utf-8")
        assert "Plotly.newPlot" in html
        assert '<script src="https://' not in html
    r = log_returns(prices)
    fig = development_chart(r, report)
    assert len(fig.data[0].x) == report["summary"]["n"]
    assert pd.Timestamp(max(fig.data[0].x)) < pd.Timestamp(CUTOFF)
    full = retrospective_chart(r, CUTOFF)
    assert len(full.data[0].x) == len(r)
    assert full.layout.shapes[0].x0 == CUTOFF


def test_invalid_inputs(prices: pd.Series) -> None:
    """Reject insufficient or degenerate histories."""
    with pytest.raises(ValueError, match="lags"):
        diagnose(prices.head(21), CUTOFF, LAGS)
    with pytest.raises(ValueError, match="non-constant"):
        diagnose(prices * 0 + 1, CUTOFF, LAGS)
