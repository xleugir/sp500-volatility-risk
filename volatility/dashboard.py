"""Read local evidence without fitting any estimators."""

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from volatility.evaluation import MODELS, load_forecasts, scores

FILES = {
    "evaluation": ["summary.json", "daily.csv"],
    "risk": ["summary.json", "daily.csv", "drawdowns.csv"],
    "baselines": ["summary.json", "forecasts.csv"],
    "ml": ["summary.json", "forecasts.csv"],
}


@dataclass
class Evidence:
    """Keep live origins separate from completed outcomes."""

    daily: pd.DataFrame
    forecasts: pd.DataFrame
    risk: pd.DataFrame
    paths: pd.DataFrame
    evaluation: dict
    report: dict


def revision(root: Path, digest: str) -> tuple[int, ...]:
    """Invalidate the UI cache when any input is regenerated."""
    return tuple(
        (root / group / digest / name).stat().st_mtime_ns
        for group, names in FILES.items()
        for name in names
    )


def read_table(path: Path, index: str) -> pd.DataFrame:
    """Preserve small variances from the writer's decimal strings."""
    frame = pd.read_csv(path, parse_dates=[index], index_col=index, engine="python")
    if not isinstance(frame.index, pd.DatetimeIndex) or frame.index.hasnans:
        raise ValueError("Invalid date column")
    return frame


def load_evidence(root: Path, digest: str) -> Evidence:
    """Require the same snapshot and calendar across all model streams."""
    folder = root / "risk" / digest
    evaluation = root / "evaluation" / digest
    report = json.loads((folder / "summary.json").read_text(encoding="utf-8"))
    summary = json.loads((evaluation / "summary.json").read_text(encoding="utf-8"))
    if (
        report["status"] != "complete"
        or report["sha256"] != digest
        or summary["sha256"] != digest
    ):
        raise ValueError("Incomplete or mismatched run")
    paths = read_table(folder / "drawdowns.csv", "date")
    dates = paths["test"].dropna().index
    if (
        not paths.index.is_unique
        or not paths.index.is_monotonic_increasing
        or not dates.equals(paths.index[-len(dates) :])
    ):
        raise ValueError("Invalid drawdown calendar")
    predictions = load_forecasts(root, digest, dates)
    daily = read_table(evaluation / "daily.csv", "origin")
    if (
        report["horizon"] != 5
        or len(dates) != report["origins"]
        or str(dates[-1].date()) != report["last"]
        or not daily.index.equals(dates[:-5])
        or len(daily) != summary["coverage"]["scored"]
        or not np.allclose(daily[MODELS], predictions.iloc[:-5], rtol=1e-8, atol=1e-16)
    ):
        raise ValueError("Stale evaluation calendar or forecasts")
    risk = read_table(folder / "daily.csv", "origin")
    keys = {(r["model"], r["level"]) for r in report["results"]}
    if keys != {(m, c) for m in MODELS for c in (0.95, 0.99)} or len(risk) != len(
        keys
    ) * len(dates):
        raise ValueError("Missing risk model or level")
    for model, level in keys:
        series = risk.loc[(risk.model == model) & (risk.level == level)]
        if (
            not series.index.equals(dates)
            or not series.loss.dropna().index.equals(daily.index)
            or not series.hit.dropna().index.equals(daily.index)
            or not np.isfinite(series[["var", "es"]]).all().all()
            or (series.es < series["var"]).any()
        ):
            raise ValueError("Invalid risk observations")
    return Evidence(daily, predictions, risk, paths, summary, report)


def ranking(frame: pd.DataFrame) -> pd.DataFrame:
    """Recompute metrics on exactly the displayed set of origins."""
    losses = frame[["loss_" + m for m in MODELS]].rename(columns=lambda s: s[5:])
    metrics = scores(frame.actual, frame[MODELS], losses)
    return pd.DataFrame(metrics).T.sort_values("qlike")[
        ["qlike", "mae", "rmse", "under_pct"]
    ]


def latest(data: Evidence, level: float) -> pd.DataFrame:
    """Read forecasts at the last close only, with no realized outcome."""
    last = data.forecasts.iloc[-1]
    risk = data.risk.loc[
        (data.risk.index == last.name) & (data.risk.level == level)
    ].set_index("model")
    return pd.DataFrame(
        {
            "Annualized vol (%)": 100 * np.sqrt(252 * last),
            "Five-session SD (%)": 100 * np.sqrt(5 * last),
            "VaR (log %)": risk["var"],
            "ES (log %)": risk.es,
        }
    ).loc[MODELS]
