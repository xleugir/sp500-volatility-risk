"""Close-time daily variance forecasts averaged across five future sessions."""

import json
import warnings
from dataclasses import asdict, dataclass
from pathlib import Path

import arch
import numpy as np
import pandas as pd

from volatility.data import Snapshot, log_returns
from volatility.validation import monthly_origins


def historical(r: pd.Series, decay: float) -> pd.DataFrame:
    """Seed EWMA once at observation 20, then incorporate each new square once."""
    if len(r) < 20 or not 0 < decay < 1:
        raise ValueError("Need 20 returns and decay between zero and one")
    squares = r.pow(2)
    hv = squares.rolling(20).mean().iloc[19:]
    state = float(hv.iloc[0])
    ewma = [state]
    for square in squares.iloc[20:]:
        state = decay * state + (1 - decay) * square
        ewma.append(state)
    return pd.DataFrame({"HV20": hv, "EWMA": ewma}, index=hv.index)


@dataclass(frozen=True)
class Garch:
    """Zero-mean GARCH parameters in squared percentage-point units."""

    omega: float
    alpha: float
    beta: float

    @property
    def persistence(self) -> float:
        """Return the multiplier for expected future conditional variance."""
        return self.alpha + self.beta

    def __post_init__(self) -> None:
        """Allow the integrated boundary within numerical tolerance, without clipping."""
        if (
            not np.isfinite([self.omega, self.alpha, self.beta]).all()
            or self.omega <= 0
            or min(self.alpha, self.beta) < 0
            or self.persistence > 1 + 1e-8
        ):
            raise ValueError(f"Invalid GARCH parameters: {self}")

    def path(self, state: float, observed: float) -> np.ndarray:
        """Use today's decimal return once, then integrate over future shocks."""
        h = self.omega + self.alpha * (100 * observed) ** 2 + self.beta * state
        values = [h]
        for _ in range(4):
            h = self.omega + self.persistence * h
            values.append(h)
        return np.array(values)

    def filter_block(self, state: float, block: pd.Series) -> pd.Series:
        """Carry only the one-step state forward and return decimal daily variance."""
        means = []
        for observed in block:
            path = self.path(state, observed)
            state = path[0]
            means.append(path.mean() / 10000)
        return pd.Series(means, index=block.index, name="GARCH")


def fit_once(history: pd.Series, limit: int, record: dict) -> tuple[Garch, float]:
    """Estimate on a closed prefix and cross-check all horizons at the refit."""
    model = arch.arch_model(
        100 * history, mean="Zero", vol="GARCH", p=1, q=1, dist="normal", rescale=False
    )
    fit = model.fit(disp="off", show_warning=False, options={"maxiter": limit})
    record.update(
        flag=int(fit.convergence_flag), message=str(fit.optimization_result.message)
    )
    if fit.convergence_flag != 0:
        raise ValueError("GARCH fit did not converge")
    params = Garch(*map(float, fit.params))
    state = float(fit.conditional_volatility.iloc[-1]) ** 2
    if not np.isfinite(state) or state <= 0:
        raise ValueError("Invalid filtered variance")
    expected = (
        fit.forecast(horizon=5, method="analytic", reindex=False)
        .variance.iloc[-1]
        .to_numpy()
    )
    path = params.path(state, history.iloc[-1])
    if not np.allclose(path, expected, rtol=1e-9, atol=1e-12):
        raise ValueError("GARCH recursion disagrees with arch")
    record.update(
        **asdict(params),
        persistence=params.persistence,
        boundary=bool(params.persistence >= 1 - 1e-8),
        max_abs_error=float(np.max(np.abs(path - expected)) / 10000),
    )
    return params, state


def refit(
    history: pd.Series, limits: list[int], journal: list[dict]
) -> tuple[Garch, float]:
    """Record every attempt and stop if a monthly forecast cannot be produced."""
    day = str(history.index[-1].date())
    for limit in limits:
        record = {"refit": day, "n": len(history), "maxiter": limit}
        journal.append(record)
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            try:
                return fit_once(history, limit, record)
            except (
                ValueError,
                ArithmeticError,
                np.linalg.LinAlgError,
                RuntimeError,
            ) as exc:
                record["error"] = str(exc)
            finally:
                record["warnings"] = [str(w.message) for w in caught]
    raise ValueError(f"GARCH failed on {day}, see fit journal")


def forecast(
    r: pd.Series,
    test_start: str,
    decay: float,
    iteration_limits: list[int],
    journal: list[dict],
) -> pd.DataFrame:
    """Fit on expanding prefixes, updating state at every observed test close."""
    if (
        not r.index.is_unique
        or not r.index.is_monotonic_increasing
        or not np.isfinite(r).all()
    ):
        raise ValueError("Expected finite returns in strictly increasing order")
    blocks = monthly_origins(r.index, test_start)
    result = historical(r, decay).reindex(r.loc[test_start:].index)
    if result.isna().any().any():
        raise ValueError("Incomplete 20-session warm-up at test start")
    paths = []
    for dates in blocks:
        params, state = refit(r.loc[: dates[0]], iteration_limits, journal)
        paths.append(params.filter_block(state, r.loc[dates]))
    result["GARCH"] = pd.concat(paths)
    if not np.isfinite(result.to_numpy()).all() or (result <= 0).any().any():
        raise ValueError("Non-positive, missing or non-finite baseline forecast")
    return result.rename_axis("origin")


def save_baselines(
    snapshot: Snapshot,
    output: Path,
    test_start: str,
    decay: float,
    iteration_limits: list[int],
) -> dict:
    """Write all origins locally, including unscored dates, and persist failures."""
    r = log_returns(snapshot.prices)
    journal = []
    output.mkdir(parents=True, exist_ok=True)
    summary = output / "summary.json"
    summary.write_text(
        json.dumps({"status": "incomplete", "sha256": snapshot.sha256}),
        encoding="utf-8",
    )
    try:
        table = forecast(r, test_start, decay, iteration_limits, journal)
    finally:
        (output / "fits.json").write_text(
            json.dumps(journal, indent=2, allow_nan=False), encoding="utf-8"
        )
    fits = [row for row in journal if "error" not in row]
    persistence = [row["persistence"] for row in fits]
    report = {
        "status": "complete",
        "sha256": snapshot.sha256,
        "arch": arch.__version__,
        "decay": decay,
        "origins": len(table),
        "first": str(table.index[0].date()),
        "complete_targets": max(len(table) - 5, 0),
        "last_scorable": str(table.index[-6].date()) if len(table) > 5 else None,
        "missing": table.isna().sum().to_dict(),
        "monthly_fits": len(fits),
        "failed_attempts": len(journal) - len(fits),
        "boundary_fits": sum(row["boundary"] for row in fits),
        "persistence_range": [min(persistence), max(persistence)],
        "max_arch_error": max(row["max_abs_error"] for row in fits),
        "latest_unscored": str(table.index[-1].date()),
        "latest_annualized_pct": (100 * np.sqrt(252 * table.iloc[-1])).to_dict(),
    }
    table.to_csv(output / "forecasts.csv")
    summary.write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")
    return report
