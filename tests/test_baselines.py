"""Check baseline units, daily state updates, retries and chronological isolation."""

import json
from pathlib import Path

import arch
import numpy as np
import pandas as pd
import pytest

from volatility import baselines
from volatility.baselines import Garch, forecast, historical, refit, save_baselines
from volatility.data import Snapshot, log_returns


@pytest.fixture
def prices() -> pd.Series:
    """Simulate a heteroskedastic history ending in two test months."""
    rng = np.random.default_rng(42)
    dates = pd.bdate_range(end="2020-02-14", periods=600)
    state = 1.0
    values = []
    for shock in rng.normal(size=len(dates)):
        observed = np.sqrt(state) * shock
        values.append(observed)
        state = 0.05 + 0.15 * observed**2 + 0.8 * state
    return pd.Series(100 * np.exp(np.cumsum(values) / 100), index=dates)


def test_historical_seed_and_updates() -> None:
    """Check that the seed includes exactly 20 returns with no centering."""
    r = pd.Series([0.01] * 20 + [-0.03, 0.02])
    result = historical(r, 0.94)
    assert result.index.tolist() == [19, 20, 21]
    assert result["HV20"].tolist() == pytest.approx([0.0001, 0.00014, 0.000155])
    assert result["EWMA"].tolist() == pytest.approx([0.0001, 0.000148, 0.00016312])


def test_garch_horizons_and_scale() -> None:
    """Check percentage input, five-step mean and use of h1 as next state."""
    model = Garch(0.1, 0.2, 0.5)
    path = model.path(1.0, -0.02)
    assert path == pytest.approx([1.4, 1.08, 0.856, 0.6992, 0.58944])
    block = model.filter_block(1.0, pd.Series([-0.02, 0.01]))
    assert block.iloc[0] == pytest.approx(path.mean() / 10000)
    assert block.iloc[1] == pytest.approx(model.path(1.4, 0.01).mean() / 10000)


@pytest.mark.parametrize(
    "params", [(0, 0.1, 0.8), (0.1, -0.1, 0.8), (0.1, 0.5, 0.6), (np.nan, 0.1, 0.8)]
)
def test_invalid_fit(params: tuple[float, float, float]) -> None:
    """Reject invalid or explosive fits."""
    with pytest.raises(ValueError, match="parameters"):
        Garch(*params)


def test_fixed_parameters_vs_arch(prices: pd.Series) -> None:
    """Independently refilter each close with the month's frozen parameters."""
    r = log_returns(prices)
    journal = []
    result = forecast(r, "2020-01-02", 0.94, [200, 1000], journal)
    assert [entry["refit"] for entry in journal] == ["2020-01-02", "2020-02-03"]
    for entry in journal:
        date = pd.Timestamp(entry["refit"])
        assert entry["n"] == len(r.loc[:date])
        params = [entry[key] for key in ("omega", "alpha", "beta")]
        for day in result.index[result.index.month == date.month]:
            fitted = arch.arch_model(100 * r.loc[:day], mean="Zero", rescale=False).fix(
                params
            )
            expected = (
                fitted.forecast(horizon=5, reindex=False).variance.iloc[-1].mean()
                / 10000
            )
            assert result.at[day, "GARCH"] == pytest.approx(
                expected, rel=1e-9, abs=1e-14
            )


def test_forecast_invariance(prices: pd.Series) -> None:
    """Perturb every future close, including the next refit, or remove the future."""
    t = pd.Timestamp("2020-01-16")
    changed = prices.copy()
    mask = prices.index > t
    changed.loc[mask] *= np.exp(np.linspace(0.01, 0.3, mask.sum()))

    def run(p: pd.Series) -> pd.DataFrame:
        return forecast(log_returns(p), "2020-01-02", 0.94, [200, 1000], [])

    original = run(prices)
    for alternative in (changed, prices.loc[:t]):
        pd.testing.assert_frame_equal(
            original.loc[:t], run(alternative).loc[:t], check_exact=True
        )


def test_retry_and_failure_journal(
    prices: pd.Series, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A failed fit remains visible even if a later attempt succeeds."""
    original = baselines.fit_once

    def fail_first(history: pd.Series, limit: int, record: dict) -> tuple[Garch, float]:
        if limit == 1:
            raise ValueError("synthetic failure")
        return original(history, limit, record)

    monkeypatch.setattr(baselines, "fit_once", fail_first)
    journal = []
    refit(log_returns(prices), [1, 1000], journal)
    assert journal[0]["error"] == "synthetic failure"
    assert journal[1]["flag"] == 0
    sample = Snapshot(prices, pd.DatetimeIndex([]), "synthetic")
    with pytest.raises(ValueError, match="GARCH failed"):
        save_baselines(sample, tmp_path, "2020-01-02", 0.94, [1])
    assert (
        json.loads((tmp_path / "fits.json").read_text())[0]["error"]
        == "synthetic failure"
    )
    assert not (tmp_path / "forecasts.csv").exists()
    assert json.loads((tmp_path / "summary.json").read_text())["status"] == "incomplete"


def test_saved_coverage(prices: pd.Series, tmp_path: Path) -> None:
    """Keep the live tail and mark a completed run explicitly."""
    snapshot = Snapshot(prices, pd.DatetimeIndex([]), "synthetic")
    report = save_baselines(snapshot, tmp_path, "2020-01-02", 0.94, [200, 1000])
    table = pd.read_csv(tmp_path / "forecasts.csv", index_col="origin")
    assert report["status"] == "complete"
    assert report["complete_targets"] == len(table) - 5
    assert report["last_scorable"] == table.index[-6]
    assert report["latest_unscored"] == table.index[-1]
    assert report["missing"] == {"HV20": 0, "EWMA": 0, "GARCH": 0}
    for model in table:
        assert report["latest_annualized_pct"][model] == pytest.approx(
            100 * np.sqrt(252 * table[model].iloc[-1])
        )
