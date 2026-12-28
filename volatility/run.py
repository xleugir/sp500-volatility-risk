"""Command-line entry point for the offline forecast and risk pipeline."""

import argparse
import csv
import json
import tomllib
from pathlib import Path

from volatility.data import Snapshot, load_snapshot, log_returns


def audit(snapshot: Snapshot, reference_sha256: str, review_gap_days: int) -> dict:
    """Report observed counts and calendar anomalies without exporting prices."""
    prices = snapshot.prices
    returns = log_returns(prices)
    return {
        "sha256": snapshot.sha256,
        "snapshot": "reference"
        if snapshot.sha256 == reference_sha256
        else "different from reference",
        "first_close": str(prices.index[0].date()),
        "last_close": str(prices.index[-1].date()),
        "rows": len(prices) + len(snapshot.missing),
        "missing_closes": len(snapshot.missing),
        "observed_closes": len(prices),
        "log_returns": len(returns),
        "absent_weekdays": snapshot.absent_weekdays().strftime("%Y-%m-%d").tolist(),
        "max_gap_days": int(prices.index.to_series().diff().dt.days.max()),
        "gaps_for_review": snapshot.long_gaps(review_gap_days),
    }


def main() -> None:
    """Print a JSON audit for the configured snapshot or a user-supplied path."""
    with Path("config.toml").open("rb") as stream:
        config = tomllib.load(stream)
    settings = config["data"]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=settings.pop("path"))
    parser.add_argument(
        "--risk",
        action="store_true",
        help="Backtest five-session risk using existing forecasts",
    )
    parser.add_argument(
        "--gamma",
        action="store_true",
        help="Run the separate exploratory Gamma comparison",
    )
    parser.add_argument(
        "--evaluate",
        action="store_true",
        help="Score existing forecast files without refitting",
    )
    parser.add_argument(
        "--ml",
        action="store_true",
        help="Tune on development folds and forecast with frozen settings",
    )
    parser.add_argument(
        "--baselines",
        action="store_true",
        help="Forecast HV20, EWMA and GARCH after each close",
    )
    parser.add_argument(
        "--features",
        action="store_true",
        help="Build predictors, labels and purged calendars",
    )
    parser.add_argument(
        "--diagnostics",
        action="store_true",
        help="Save development tests and offline charts",
    )
    parser.add_argument(
        "--mode",
        choices=("full", "smoke"),
        help="Run all core stages on real or synthetic data",
    )
    args = parser.parse_args()
    if args.mode:
        args.ml = args.baselines = args.features = True
        args.evaluate = args.diagnostics = args.risk = True
    root = Path("artifacts")
    if args.mode == "smoke":
        from volatility.smoke import synthetic_input

        root = root / "smoke"
        args.data = synthetic_input(root, config)
    try:
        snapshot = load_snapshot(args.data)
        report = audit(snapshot, **settings)
        if args.mode == "smoke":
            report["snapshot"] = "synthetic"
        if args.ml:
            from volatility.ml import save_ml

            output = root / "ml" / snapshot.sha256
            report["ml"] = save_ml(snapshot, output, config)
            report["ml_directory"] = str(output)
        if args.baselines:
            from volatility.baselines import save_baselines

            output = root / "baselines" / snapshot.sha256
            report["baselines"] = save_baselines(
                snapshot,
                output,
                config["validation"]["test_start"],
                **config["baselines"],
            )
            report["baseline_directory"] = str(output)
        if args.evaluate:
            from volatility.evaluation import evaluate

            output = root / "evaluation" / snapshot.sha256
            results = evaluate(
                snapshot,
                root,
                config["validation"]["test_start"],
                config["evaluation"],
            )
            report["evaluation"] = results["scores"]["all"]
            report["evaluation_directory"] = str(output)
        if args.features:
            from volatility.validation import prepare

            output = root / "features" / snapshot.sha256
            report["features"] = prepare(
                snapshot, output, config["features"], config["validation"]
            )
            report["feature_directory"] = str(output)
        if args.diagnostics:
            from volatility.charts import save_diagnostics

            output = root / "diagnostics" / snapshot.sha256
            save_diagnostics(snapshot, output, **config["diagnostics"])
            report["diagnostics"] = str(output)
        if args.risk:
            from volatility.risk import run_risk

            results = run_risk(
                snapshot,
                root,
                config["validation"]["test_start"],
                **config["risk"],
            )
            report["risk"] = results["drawdowns"]
            report["risk_directory"] = str(root / "risk" / snapshot.sha256)
        if args.gamma:
            from volatility.gamma import run_gamma

            report["gamma"] = run_gamma(snapshot, root, config)
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
