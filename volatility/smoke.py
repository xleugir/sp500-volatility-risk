"""Deterministic fixture for a small offline pipeline run."""

from pathlib import Path

import numpy as np
import pandas as pd


def synthetic_input(root: Path, config: dict) -> Path:
    """Create an isolated two-refit sample and trim this run's compute budget."""
    settings = config["smoke"]
    dates = pd.bdate_range(settings["start"], settings["end"])
    rng = np.random.default_rng(config["ml"]["seed"])
    returns = rng.normal(0, 0.01, len(dates))
    frame = pd.DataFrame(
        {"observation_date": dates, "SP500": 100 * np.exp(returns.cumsum())}
    )
    root.mkdir(exist_ok=True, parents=True)
    source = root / "synthetic.csv"
    frame.to_csv(source, index=False)
    for model in ("rf", "xgb"):
        config["ml"][model]["n_estimators"] = settings["trees"]
    config["ml"]["threads"] = 1
    config["evaluation"]["replications"] = settings["replications"]
    for row in config["gamma"]["candidates"]:
        row[0] = settings["trees"]
    return source
