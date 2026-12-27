"""Expanding training sets with an explicit close-time information boundary."""

import json
from itertools import pairwise
from pathlib import Path

import pandas as pd

from volatility.data import Snapshot, log_returns
from volatility.features import predictors, targets


def training_origins(labels: pd.DataFrame, as_of: pd.Timestamp) -> pd.DatetimeIndex:
    """Allow a target ending at today's close, never one ending tomorrow."""
    available = labels["label_end"].le(as_of) & labels["variance"].notna()
    train = labels.index[available & (labels.index < as_of)]
    if train.empty:
        raise ValueError(f"No training labels available at {as_of.date()}")
    if labels.loc[train, "label_end"].max() > as_of:
        raise ValueError("Training label crosses the refit date")
    return train


def validation_folds(
    labels: pd.DataFrame, boundaries: list[str]
) -> list[pd.DatetimeIndex]:
    """Group validation origins into successive intervals with a hard year-end cutoff."""
    dates = pd.DatetimeIndex(boundaries)
    if len(dates) != 4 or not dates.is_unique or not dates.is_monotonic_increasing:
        raise ValueError("Provide four increasing boundaries for three folds")
    dev = labels.index[labels["label_end"].lt(dates[-1]) & labels["variance"].notna()]
    folds = [dev[(dev >= start) & (dev < end)] for start, end in pairwise(dates)]
    if any(fold.empty for fold in folds):
        raise ValueError("Insufficient development history for all three folds")
    return folds


def monthly_origins(index: pd.DatetimeIndex, test_start: str) -> list[pd.DatetimeIndex]:
    """Include live origins, even in a month with no completed targets yet."""
    test = index[index >= pd.Timestamp(test_start)]
    if test.empty:
        raise ValueError("No test origins available")
    months = test.to_period("M")
    return [test[months == month] for month in months.unique()]


def split_record(labels: pd.DataFrame, origins: pd.DatetimeIndex) -> dict:
    """Describe the information available at the first forecast in a block."""
    refit = origins[0]
    train = training_origins(labels, refit)
    end = labels.loc[origins, "label_end"]
    return {
        "train_start": str(train[0].date()),
        "train_last_origin": str(train[-1].date()),
        "train_last_end": str(labels.loc[train, "label_end"].max().date()),
        "train_n": len(train),
        "purged": int((labels.index < refit).sum()) - len(train),
        "first_origin": str(refit.date()),
        "last_origin": str(origins[-1].date()),
        "origins": len(origins),
        "complete": int(end.count()),
        "last_end": str(end.max().date()) if end.notna().any() else None,
    }


def prepare(snapshot: Snapshot, output: Path, features: dict, validation: dict) -> dict:
    """Save aligned local matrices and the auditable refit calendar."""
    r = log_returns(snapshot.prices)
    x = predictors(r, **features)
    labels = targets(r).loc[x.index]
    folds = validation_folds(labels, validation["boundaries"])
    blocks = monthly_origins(x.index, validation["test_start"])
    test = labels.loc[blocks[0][0] :]
    complete = test.index[test["variance"].notna()]
    summary = {
        "sha256": snapshot.sha256,
        "columns": x.shape[1],
        "warmup": len(r) - len(x),
        "first_origin": str(x.index[0].date()),
        "rows": len(x),
        "complete": int(labels["variance"].count()),
        "validation": [split_record(labels, fold) for fold in folds],
        "test_months": len(blocks),
        "test_origins": len(test),
        "test_complete": len(complete),
        "test_first": str(test.index[0].date()),
        "test_last_complete": str(complete[-1].date()) if len(complete) else None,
        "latest": str(x.index[-1].date()),
    }
    calendar = [split_record(labels, block) for block in blocks]
    output.mkdir(parents=True, exist_ok=True)
    x.to_csv(output / "predictors.csv")
    labels.to_csv(output / "targets.csv")
    (output / "calendar.json").write_text(
        json.dumps({**summary, "monthly": calendar}, indent=2), encoding="utf-8"
    )
    return summary
