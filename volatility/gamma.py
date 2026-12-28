"""Exploratory Gamma extension on a previously examined evaluation period."""

import platform
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

from volatility.data import Snapshot, log_returns
from volatility.evaluation import load_forecasts, paired_intervals, regimes, scores
from volatility.features import predictors, targets
from volatility.losses import FLOOR, qlike
from volatility.ml import SCALE, dump, evaluate, walk_forward
from volatility.validation import split_record, validation_folds

FIELDS = (
    "n_estimators",
    "max_depth",
    "min_child_weight",
    "subsample",
    "colsample_bytree",
    "reg_alpha",
    "reg_lambda",
)


def candidates(config: dict) -> list[dict]:
    """Use exactly the declared rows, never their Cartesian product."""
    fixed = {
        "objective": "reg:gamma",
        "device": "cpu",
        "tree_method": "hist",
        "learning_rate": config["gamma"]["learning_rate"],
        "random_state": config["ml"]["seed"],
        "n_jobs": config["ml"]["threads"],
    }
    return [
        fixed | dict(zip(FIELDS, row, strict=True))
        for row in config["gamma"]["candidates"]
    ]


def tune(x: pd.DataFrame, labels: pd.DataFrame, config: dict) -> dict:
    """Rank by pooled validation QLIKE, breaking ties in grid order."""
    bounds = config["validation"]["boundaries"]
    if pd.Timestamp(bounds[-1]) > pd.Timestamp(config["validation"]["test_start"]):
        raise ValueError("Development overlaps test")
    dev = labels.loc[labels["label_end"] < pd.Timestamp(bounds[-1])]
    folds = validation_folds(dev, bounds)
    trials = {}
    for i, params in enumerate(candidates(config), 1):
        key = f"G{i}"
        trials[key] = evaluate("xgb", params, x.loc[dev.index], dev, folds)
        print(f"{key} validation QLIKE {trials[key]['qlike']:.6f}", flush=True)
    winner = min(trials, key=lambda key: trials[key]["qlike"])
    return {
        "folds": [split_record(dev, dates) for dates in folds],
        "trials": trials,
        "winner": winner,
        "selected": trials[winner]["params"],
    }


def compare(r: pd.Series, table: pd.DataFrame, settings: dict) -> dict:
    """Apply the original metrics, dates, stress rule and paired block draws."""
    actual = targets(r).loc[table.index, "variance"].iloc[:-5]
    if actual.empty or not np.isfinite(actual).all() or (actual < 0).any():
        raise ValueError("Incomplete evaluation targets")
    pred = table.loc[actual.index]
    losses = pd.DataFrame(
        {
            name: qlike(actual.to_numpy(), pred[name].to_numpy())
            for name in pred.columns
        },
        index=actual.index,
    )
    groups = regimes(r, actual.index, settings)
    return {
        "scored": len(actual),
        "last_scored": str(actual.index[-1].date()),
        "scores": {
            name: scores(actual.loc[idx], pred.loc[idx], losses.loc[idx])
            for name, idx in groups.items()
        },
        "paired": paired_intervals(losses, settings, ("gamma",))["gamma"],
    }


def run_gamma(snapshot: Snapshot, root: Path, config: dict) -> dict:
    """Freeze tuning before monthly refits, writing only to the Gamma directory."""
    start = perf_counter()
    folder = root / "gamma" / snapshot.sha256
    folder.mkdir(parents=True, exist_ok=True)
    summary = folder / "summary.json"
    dump(summary, {"status": "incomplete", "sha256": snapshot.sha256})
    test_start = config["validation"]["test_start"]
    r = log_returns(snapshot.prices)
    x = predictors(r, **config["features"])
    labels = targets(r).loc[x.index]
    search = tune(x, labels, config)
    metadata = {
        "sha256": snapshot.sha256,
        "python": platform.python_version(),
        "versions": {
            pkg: version(pkg) for pkg in ("xgboost", "numpy", "pandas", "scikit-learn")
        },
        "scale": SCALE,
        "floor": FLOOR,
        "config": config,
        "selection_seconds": perf_counter() - start,
    }
    dump(folder / "selection.json", {**metadata, **search})
    print(f"Frozen {search['winner']}. Starting monthly forecasts.", flush=True)
    original = load_forecasts(root, snapshot.sha256, r.loc[test_start:].index)
    forecasts, journal = walk_forward(
        x, labels, test_start, {"xgb": search["selected"]}
    )
    if not forecasts.index.equals(original.index):
        raise ValueError("Gamma coverage differs from the original calendar")
    forecasts.columns = ["gamma"]
    forecasts.to_csv(folder / "forecasts.csv")
    dump(folder / "refits.json", {"monthly": journal})
    comparison = compare(r, original.join(forecasts), config["evaluation"])
    dump(folder / "comparison.json", comparison)
    report = {
        "status": "complete",
        "exploratory": True,
        "sha256": snapshot.sha256,
        "winner": search["winner"],
        "origins": len(forecasts),
        "refits": len(journal),
        "min_raw": min(row["xgb"]["min_raw"] for row in journal),
        "floored": sum(row["xgb"]["floored"] for row in journal),
        "latest_unscored": str(forecasts.index[-1].date()),
        "latest_annualized_pct": float(100 * np.sqrt(252 * forecasts.gamma.iloc[-1])),
        "overall": comparison["scores"]["all"]["gamma"],
        "seconds": perf_counter() - start,
    }
    dump(summary, report)
    return report
