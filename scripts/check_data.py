"""Offline data audit and independent HV20 reference. Python standard library only."""
import argparse
import csv
import hashlib
import math
import statistics
from datetime import date
from pathlib import Path

DEFAULT = Path(__file__).resolve().parents[1] / "data" / "raw" / "SP500.csv"


def load(path):
    prices = []
    missing = 0
    previous = None
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != ["observation_date", "SP500"]:
            raise ValueError(f"Unexpected columns: {reader.fieldnames}")
        for line, row in enumerate(reader, 2):
            if None in row or None in row.values():
                raise ValueError(f"Malformed row {line}")
            try:
                day = date.fromisoformat(row["observation_date"].strip())
            except ValueError as exc:
                raise ValueError(f"Invalid date at row {line}") from exc
            if previous is not None and day <= previous:
                raise ValueError(f"Repeated or unordered date at row {line}")
            previous = day
            raw = row["SP500"].strip()
            if raw in {"", "."}:
                missing += 1
                continue
            try:
                value = float(raw)
            except ValueError as exc:
                raise ValueError(f"Invalid price at row {line}") from exc
            if not math.isfinite(value) or value <= 0:
                raise ValueError(f"Invalid price at row {line}")
            prices.append((day, value))
    return prices, missing


def reference(prices):
    # Return at index t is observable at close t. Index 0 has no return.
    r2 = [math.nan] + [
        math.log(b[1] / a[1]) ** 2 for a, b in zip(prices, prices[1:])
    ]
    for t in range(20, len(prices) - 5):
        day = prices[t][0]
        if day < date(2020, 1, 1):
            continue
        forecast = statistics.fmean(r2[t - 19 : t + 1])
        target = statistics.fmean(r2[t + 1 : t + 6])
        error = 100 * (math.sqrt(252 * forecast) - math.sqrt(252 * target))
        ratio = max(target, 1e-12) / max(forecast, 1e-12)
        yield day, error, ratio - math.log(ratio) - 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, nargs="?", default=DEFAULT)
    args = parser.parse_args()
    prices, missing = load(args.csv)
    if len(prices) < 26:
        raise ValueError("At least 26 closing prices are required")
    print("SHA256:", hashlib.sha256(args.csv.read_bytes()).hexdigest())
    print("Range:", prices[0][0], "to", prices[-1][0])
    print("Rows:", len(prices) + missing, "Missing:", missing)
    print("Closes:", len(prices), "Log returns:", len(prices) - 1)
    records = list(reference(prices))
    if not records:
        raise ValueError("No complete five-session window since 2020")
    dates, errors, losses = zip(*records)
    print("HV20 origins:", dates[0], "to", dates[-1], "N:", len(records))
    print(f"MAE (annualized vol points): {statistics.fmean(map(abs, errors)):.6f}")
    print(f"RMSE (same units): {math.sqrt(statistics.fmean(e**2 for e in errors)):.6f}")
    print(f"QLIKE: {statistics.fmean(losses):.6f}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, csv.Error) as exc:
        raise SystemExit(f"Data check failed: {exc}") from exc
