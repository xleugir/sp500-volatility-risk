"""Development-only model selection and monthly expanding-window prediction."""

import json
import platform
from importlib.metadata import version
from itertools import product
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from xgboost import XGBRegressor

from volatility.data import Snapshot, log_returns
from volatility.features import predictors, targets
from volatility.losses import FLOOR, positive, qlike
from volatility.validation import (
    monthly_origins,
    split_record,
    training_origins,
    validation_folds,
)

MODELS = {"rf": RandomForestRegressor, "xgb": XGBRegressor}
SCALE = 10000.0


def grid(name: str, settings: dict) -> list[dict]:
    """Expand the declared grid in TOML order, which also breaks exact ties."""
    spec = settings[name]
    choices = [value if isinstance(value, list) else [value] for value in spec.values()]
    common = {"random_state": settings["seed"], "n_jobs": settings["threads"]}
    if name == "xgb":
        common.update(device="cpu", tree_method="hist")
    return [dict(zip(spec, row, strict=True)) | common for row in product(*choices)]


def fit_block(
    name: str,
    params: dict,
    x: pd.DataFrame,
    labels: pd.DataFrame,
    dates: pd.DatetimeIndex,
) -> tuple[np.ndarray, dict]:
    """Fit once after the first close and predict each row with frozen weights."""
    train = training_origins(labels, dates[0])
    y = labels.loc[train, "variance"].to_numpy()
    if not np.isfinite(y).all() or (y < 0).any():
        raise ValueError("Invalid training variance")
    gamma = params.get("objective") == "reg:gamma"
    if gamma and (y <= 0).any():
        raise ValueError("Gamma requires strictly positive training targets")
    model = MODELS[name](**params)
    start = perf_counter()
    model.fit(x.loc[train], y * SCALE)
    raw = np.asarray(model.predict(x.loc[dates]), dtype=float) / SCALE
    if gamma and (raw <= 0).any():
        raise ValueError("Non-positive raw Gamma forecast")
    predictions = positive(raw)
    metrics = {
        "seconds": perf_counter() - start,
        "floored": int((raw < FLOOR).sum()),
    }
    if gamma:
        fitted = np.asarray(model.predict(x.loc[train]), dtype=float) / SCALE
        metrics["train_qlike"] = float(qlike(y, fitted).mean())
        metrics["min_raw"] = float(raw.min())
    return predictions, metrics


def evaluate(
    name: str,
    params: dict,
    x: pd.DataFrame,
    labels: pd.DataFrame,
    folds: list[pd.DatetimeIndex],
) -> dict:
    """Give each validation origin equal weight across differently sized folds."""
    records, losses = [], []
    for dates in folds:
        pred, metrics = fit_block(name, params, x, labels, dates)
        loss = qlike(labels.loc[dates, "variance"].to_numpy(), pred)
        records.append({**metrics, "n": len(loss), "qlike": float(loss.mean())})
        losses.append(loss)
    return {
        "params": params,
        "folds": records,
        "qlike": float(np.concatenate(losses).mean()),
    }


def select(
    x: pd.DataFrame, labels: pd.DataFrame, boundaries: list[str], settings: dict
) -> dict:
    """Remove all labels crossing the development cutoff before any fit."""
    cutoff = pd.Timestamp(boundaries[-1])
    dev = labels.loc[labels["label_end"] < cutoff]
    x_dev = x.loc[dev.index]
    folds = validation_folds(dev, boundaries)
    trials, winners = {}, {}
    for name in MODELS:
        trials[name] = [
            evaluate(name, params, x_dev, dev, folds) for params in grid(name, settings)
        ]
        winners[name] = min(trials[name], key=lambda row: row["qlike"])["params"].copy()
    return {
        "folds": [split_record(dev, dates) for dates in folds],
        "trials": trials,
        "selected": winners,
    }


def walk_forward(
    x: pd.DataFrame, labels: pd.DataFrame, test_start: str, selected: dict
) -> tuple[pd.DataFrame, list[dict]]:
    """Apply selected settings to monthly refits, including incomplete live origins."""
    table = pd.DataFrame(
        index=x.loc[test_start:].index, columns=list(selected), dtype=float
    )
    journal = []
    for dates in monthly_origins(x.index, test_start):
        record = split_record(labels, dates)
        for name, params in selected.items():
            pred, record[name] = fit_block(name, params, x, labels, dates)
            table.loc[dates, name] = pred
        journal.append(record)
    if not np.isfinite(table.to_numpy()).all() or (table <= 0).any().any():
        raise ValueError("Incomplete or invalid monthly predictions")
    return table, journal


def dump(path: Path, payload: dict) -> None:
    """Store strict JSON so invalid numbers cannot silently enter the audit."""
    path.write_text(json.dumps(payload, indent=2, allow_nan=False), encoding="utf-8")


def save_ml(snapshot: Snapshot, output: Path, config: dict) -> dict:
    """Freeze the development search on disk before testing and save local outputs."""
    start = perf_counter()
    output.mkdir(parents=True, exist_ok=True)
    summary = output / "summary.json"
    dump(summary, {"status": "incomplete", "sha256": snapshot.sha256})
    validation = config["validation"]
    boundaries = validation["boundaries"]
    if pd.Timestamp(boundaries[-1]) > pd.Timestamp(validation["test_start"]):
        raise ValueError("Development overlaps test")
    r = log_returns(snapshot.prices)
    x = predictors(r, **config["features"])
    labels = targets(r).loc[x.index]
    search = select(x, labels, boundaries, config["ml"])
    metadata = {
        "sha256": snapshot.sha256,
        "python": platform.python_version(),
        "versions": {
            pkg: version(pkg) for pkg in ("numpy", "pandas", "scikit-learn", "xgboost")
        },
        "settings": config["ml"],
        "features": config["features"],
        "validation": validation,
        "scale": SCALE,
        "floor": FLOOR,
        "selection_seconds": perf_counter() - start,
    }
    dump(output / "selection.json", {**metadata, **search})
    table, journal = walk_forward(
        x, labels, validation["test_start"], search["selected"]
    )
    table.to_csv(output / "forecasts.csv")
    dump(output / "refits.json", {"monthly": journal})
    report = {
        "status": "complete",
        "sha256": snapshot.sha256,
        "selected": search["selected"],
        "origins": len(table),
        "first": str(table.index[0].date()),
        "complete_targets": int(labels.loc[table.index, "variance"].count()),
        "missing": table.isna().sum().to_dict(),
        "refits_per_model": len(journal),
        "floored": {
            name: sum(row[name]["floored"] for row in journal) for name in MODELS
        },
        "latest_unscored": str(table.index[-1].date()),
        "latest_annualized_pct": (100 * np.sqrt(252 * table.iloc[-1])).to_dict(),
        "seconds": perf_counter() - start,
    }
    dump(summary, report)
    return report
