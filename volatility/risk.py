"""Five-session long-index risk in log percentage points."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import xlogy
from scipy.stats import binomtest, chi2, norm

from volatility.data import Snapshot, log_returns
from volatility.evaluation import load_forecasts
from volatility.risk_report import render_risk

H = 5


def thresholds(variance: np.ndarray, level: float) -> tuple[np.ndarray, np.ndarray]:
    """Scale average daily variance under zero drift and uncorrelated returns."""
    if not 0.5 < level < 1 or not np.isfinite(variance).all() or (variance <= 0).any():
        raise ValueError("Invalid normal risk inputs")
    scale = 100 * np.sqrt(H * variance)
    z = norm.ppf(level)
    return scale * z, scale * norm.pdf(z) / (1 - level)


def loglik(k: int, n: int, p: float) -> float:
    """Bernoulli log likelihood including the continuous limit 0 log 0."""
    return float(xlogy(k, p) + xlogy(n - k, 1 - p))


def independence(hits: np.ndarray) -> dict:
    """Compare iid transitions with a first-order Markov alternative."""
    state = hits.astype(int)
    a, b, c, d = map(int, np.bincount(2 * state[:-1] + state[1:], minlength=4))
    out = {"transitions": [a, b, c, d], "lr": None, "p": None, "status": "undefined"}
    n = a + b + c + d
    if min(a + b, c + d, a + c, b + d) == 0:
        return out
    free = loglik(b, a + b, b / (a + b)) + loglik(d, c + d, d / (c + d))
    lr = max(0.0, 2 * (free - loglik(b + d, n, (b + d) / n)))
    smallest_expected = min(a + b, c + d) * min(a + c, b + d) / n
    return {
        **out,
        "lr": lr,
        "p": float(chi2.sf(lr, 1)),
        "status": "sparse" if smallest_expected < 5 else "ok",
    }


def backtest(loss: np.ndarray, var: np.ndarray, es: np.ndarray, level: float) -> dict:
    """Use complete non-overlapping observations in one offset only."""
    n = len(loss)
    if (
        not n
        or loss.shape != var.shape
        or es.shape != var.shape
        or not np.isfinite([loss, var, es]).all()
    ):
        raise ValueError("Expected complete aligned observations")
    hits = loss > var
    k = int(hits.sum())
    q = 1 - level
    ci = binomtest(k, n).proportion_ci(confidence_level=0.95, method="exact")
    lr = max(0.0, 2 * (loglik(k, n, k / n) - loglik(k, n, q)))
    return {
        "n": n,
        "expected": n * q,
        "violations": k,
        "frequency": k / n,
        "ci95": [float(ci.low), float(ci.high)],
        "kupiec_lr": lr,
        "kupiec_p": float(chi2.sf(lr, 1)),
        "independence": independence(hits),
        "loss_on_hits": float(loss[hits].mean()) if k else None,
        "es_on_hits": float(es[hits].mean()) if k else None,
        "es_residual": float((es - var - np.maximum(loss - var, 0) / q).mean()),
    }


def drawdown(prices: pd.Series) -> tuple[pd.Series, dict]:
    """Use the last matching peak before the first deepest trough."""
    path = prices / prices.cummax() - 1
    trough = path.idxmin()
    high = prices.loc[:trough].max()
    peak = prices.loc[:trough].loc[lambda s: s == high].index[-1]
    recovered = prices.loc[trough:].loc[lambda s: s >= high]
    return path, {
        "minimum": float(path.min()),
        "peak": str(peak.date()),
        "trough": str(trough.date()),
        "recovery": None if recovered.empty else str(recovered.index[0].date()),
    }


def assess(
    loss: pd.Series, variance: pd.Series, level: float
) -> tuple[pd.DataFrame, dict]:
    """Choose offsets before removing the five incomplete terminal outcomes."""
    var, es = thresholds(variance.to_numpy(), level)
    daily = pd.DataFrame({"loss": loss, "var": var, "es": es})
    daily["hit"] = (loss > var).astype("boolean").where(loss.notna())
    offsets = []
    for offset in range(H):
        sample = daily.iloc[offset::H].dropna(subset=["loss"])
        offsets.append(
            backtest(
                sample.loss.to_numpy(),
                sample["var"].to_numpy(),
                sample.es.to_numpy(),
                level,
            )
        )
    return daily, {
        "level": level,
        "offsets": offsets,
        "daily_n": int(loss.count()),
        "daily_hits": int(daily.hit.sum()),
    }


def run_risk(
    snapshot: Snapshot, root: Path, test_start: str, levels: list[float]
) -> dict:
    """Reuse the original five forecast streams without tuning or refitting."""
    prices = snapshot.prices
    test = prices.loc[test_start:]
    if len(test) < 2 * H:
        raise ValueError("Insufficient history for all offsets")
    forecasts = load_forecasts(root, snapshot.sha256, test.index)
    loss = -100 * log_returns(prices).rolling(H).sum().shift(-H).loc[test.index]
    if not np.isfinite(loss.iloc[:-H]).all():
        raise ValueError("Missing interior loss")
    folder = root / "risk" / snapshot.sha256
    folder.mkdir(parents=True, exist_ok=True)
    summary = folder / "summary.json"
    summary.write_text('{"status":"incomplete"}', encoding="utf-8")
    paths, events = {}, {}
    for key, series in (("full", prices), ("test", test)):
        paths[key], events[key] = drawdown(series)
    pd.DataFrame(paths).to_csv(folder / "drawdowns.csv", index_label="date")
    frames, rows = [], []
    for model in forecasts:
        for level in levels:
            daily, row = assess(loss, forecasts[model], level)
            frames.append(daily.assign(model=model, level=level))
            rows.append({"model": model, **row})
    pd.concat(frames).to_csv(folder / "daily.csv", index_label="origin")
    report = {
        "status": "complete",
        "sha256": snapshot.sha256,
        "horizon": H,
        "units": "log percent",
        "first": str(test.index[0].date()),
        "last_scored": str(test.index[-H - 1].date()),
        "last": str(test.index[-1].date()),
        "origins": len(test),
        "drawdowns": events,
        "results": rows,
    }
    (folder / "results.md").write_text(render_risk(report), encoding="utf-8")
    summary.write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")
    return report
