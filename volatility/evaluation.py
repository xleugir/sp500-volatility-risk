"""Paired forecast evaluation on complete five-session targets."""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from volatility.data import Snapshot, log_returns
from volatility.features import targets
from volatility.losses import FLOOR, qlike
from volatility.tables import render

SOURCES = {"baselines": ["HV20", "EWMA", "GARCH"], "ml": ["rf", "xgb"]}
MODELS = ["HV20", "EWMA", "GARCH", "rf", "xgb"]


def load_forecasts(root: Path, digest: str, expected: pd.DatetimeIndex) -> pd.DataFrame:
    """Fail closed on stale runs, duplicate dates, gaps or invalid values."""
    frames = []
    for source, names in SOURCES.items():
        directory = root / source / digest
        summary = json.loads((directory / "summary.json").read_text(encoding="utf-8"))
        if summary.get("status") != "complete" or summary.get("sha256") != digest:
            raise ValueError(f"Incomplete or mismatched {source} run")
        frame = pd.read_csv(
            directory / "forecasts.csv",
            index_col="origin",
            parse_dates=True,
            engine="python",
            converters={k: float for k in names},
        )
        if list(frame.columns) != names or not frame.index.equals(expected):
            raise ValueError(
                f"{source} schema or dates differ from expected test calendar"
            )
        if not np.isfinite(frame.to_numpy()).all() or (frame <= 0).any().any():
            raise ValueError(f"{source} contains invalid or missing forecasts")
        frames.append(frame)
    return pd.concat(frames, axis=1)


def stress_threshold(r: pd.Series, quantile: float, min_history: int) -> pd.Series:
    """Use all prior HV20 observations, including pre-test history, excluding today."""
    hv = r.pow(2).rolling(20).mean()
    return hv.shift(1).expanding(min_periods=min_history).quantile(quantile)


def regimes(
    r: pd.Series, index: pd.DatetimeIndex, settings: dict
) -> dict[str, pd.DatetimeIndex]:
    """Separate retrospective windows from the real-time, expanding regime."""
    threshold = stress_threshold(
        r, settings["stress_quantile"], settings["min_history"]
    ).loc[index]
    hv = r.pow(2).rolling(20).mean().loc[index]
    groups = {"all": index, "every_fifth": index[::5]}
    for key in ("covid", "year_2022"):
        start, end = settings[key]
        groups[key] = index[(index >= start) & (index <= end)]
    groups["stress"] = index[hv > threshold]
    groups["normal"] = index[hv <= threshold]
    groups["unclassified"] = index[threshold.isna()]
    return groups


def relative_gain(score: float, reference: float) -> float | None:
    """Report a positive percentage for lower loss, undefined at a zero baseline."""
    return 100 * (reference - score) / reference if reference > 0 else None


def scores(actual: pd.Series, forecasts: pd.DataFrame, losses: pd.DataFrame) -> dict:
    """Measure errors in annualized percentage points and QLIKE on variance."""
    if actual.empty:
        return {}
    result = {}
    realized = 100 * np.sqrt(252 * actual)
    for model in forecasts.columns:
        error = 100 * np.sqrt(252 * forecasts[model]) - realized
        below = error < 0
        result[model] = {
            "n": len(error),
            "mae": float(error.abs().mean()),
            "rmse": float(np.sqrt(error.pow(2).mean())),
            "qlike": float(losses[model].mean()),
            "under_count": int(below.sum()),
            "under_pct": float(100 * below.mean()),
            "mean_shortfall_pp": float(-error[below].mean()) if below.any() else None,
        }
    for row in result.values():
        for ref in ("HV20", "GARCH"):
            for metric in ("qlike", "mae", "rmse"):
                row[f"{metric}_gain_vs_{ref}"] = relative_gain(
                    row[metric], result[ref][metric]
                )
    return result


def circular_interval(
    differences: np.ndarray, block: int, replications: int, seed: int
) -> list[float]:
    """Draw uniform circular block starts, trimming each final block to length n."""
    n = len(differences)
    if min(n, block, replications) < 1 or not np.isfinite(differences).all():
        raise ValueError("Invalid bootstrap input")
    rng = np.random.default_rng(seed)
    means = np.empty(replications)
    for start in range(0, replications, 100):
        batch = min(100, replications - start)
        starts = rng.integers(0, n, size=(batch, (n + block - 1) // block))
        indices = (starts[:, :, None] + np.arange(block)).reshape(batch, -1)[:, :n] % n
        means[start : start + batch] = differences[indices].mean(axis=1)
    return np.quantile(means, [0.025, 0.975]).tolist()


def paired_intervals(
    losses: pd.DataFrame, settings: dict, models: tuple[str, ...] = ("rf", "xgb")
) -> dict:
    """Negative paired differences favor the tree model over GARCH."""
    result = {}
    for model in models:
        delta = (losses[model] - losses["GARCH"]).to_numpy()
        intervals = {
            str(b): circular_interval(
                delta, b, settings["replications"], settings["seed"]
            )
            for b in settings["blocks"]
        }
        result[model] = {"mean": float(delta.mean()), "intervals": intervals}
    return result


def floor_impact(pred: pd.Series, loss: pd.Series) -> dict:
    """Attribute total loss to floor-level predictions without excluding any dates."""
    mask = pred <= FLOOR
    total = float(loss.sum())
    return {
        "count": int(mask.sum()),
        "loss_share_pct": 100 * float(loss[mask].sum()) / total if total else None,
        "mean_contribution": float(loss[mask].sum() / len(loss)),
    }


def evaluate(snapshot: Snapshot, root: Path, test_start: str, settings: dict) -> dict:
    """Align predictions to the source calendar and save aggregate and local evidence."""
    r = log_returns(snapshot.prices)
    expected = r.loc[test_start:].index
    table = load_forecasts(root, snapshot.sha256, expected)
    actual = targets(r).loc[expected, "variance"].iloc[:-5]
    if actual.empty or not np.isfinite(actual).all() or (actual < 0).any():
        raise ValueError("Missing or invalid realized variances")
    pred = table.loc[actual.index]
    losses = pd.DataFrame(
        {name: qlike(actual.to_numpy(), pred[name].to_numpy()) for name in MODELS},
        index=actual.index,
    )
    groups = regimes(r, actual.index, settings)
    report = {
        "sha256": snapshot.sha256,
        "settings": settings,
        "coverage": {
            "expected": len(expected),
            "forecast": table.count().to_dict(),
            "missing": table.isna().sum().to_dict(),
            "common": len(table),
            "incomplete_tail": len(table) - len(actual),
            "scored": len(actual),
            "first": str(actual.index[0].date()),
            "last": str(actual.index[-1].date()),
        },
        "counts": {k: len(v) for k, v in groups.items()},
        "scores": {
            k: scores(actual.loc[v], pred.loc[v], losses.loc[v])
            for k, v in groups.items()
        },
        "paired": paired_intervals(losses, settings),
        "floor": {m: floor_impact(pred[m], losses[m]) for m in ("rf", "xgb")},
    }
    output = root / "evaluation" / snapshot.sha256
    output.mkdir(parents=True, exist_ok=True)
    daily = pred.join(actual.rename("actual")).join(losses.add_prefix("loss_"))
    for name in ("stress", "normal", "every_fifth", "covid", "year_2022"):
        daily[name] = daily.index.isin(groups[name])
    daily.to_csv(output / "daily.csv", index_label="origin")
    (output / "summary.json").write_text(
        json.dumps(report, indent=2, allow_nan=False), encoding="utf-8"
    )
    (output / "results.md").write_text(render(report), encoding="utf-8")
    return report
