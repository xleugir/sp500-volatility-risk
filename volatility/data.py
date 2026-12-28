"""Read a FRED price snapshot without changing the source or imputing closes."""

import csv
import hashlib
from dataclasses import dataclass
from io import StringIO
from itertools import pairwise
from pathlib import Path

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class Snapshot:
    """Validated observed prices and the input calendar for local audit."""

    prices: pd.Series
    missing: pd.DatetimeIndex
    sha256: str

    def absent_weekdays(self) -> pd.DatetimeIndex:
        """Find weekdays omitted entirely, including possible exchange holidays."""
        dates = self.prices.index.union(self.missing)
        return pd.bdate_range(dates.min(), dates.max()).difference(dates)

    def long_gaps(self, days: int) -> list[tuple[str, str]]:
        """Flag intervals longer than the calendar-day threshold for review."""
        dates = self.prices.index
        return [
            (a.date().isoformat(), b.date().isoformat())
            for a, b in pairwise(dates)
            if (b - a).days > days
        ]


def _read_rows(raw: bytes) -> pd.DataFrame:
    """Check row widths before parsing so a missing field cannot look blank."""
    reader = csv.reader(StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    columns = ["observation_date", "SP500"]
    if next(reader, None) != columns:
        raise ValueError(f"Expected columns {columns}")
    rows = []
    for row in reader:
        if len(row) != 2:
            raise ValueError(f"Malformed CSV row at line {reader.line_num}")
        rows.append((row[0].strip(), row[1].strip()))
    return pd.DataFrame(rows, columns=columns)


def load_snapshot(path: Path) -> Snapshot:
    """Validate all dates first, then accept only positive finite observed closes."""
    raw = path.read_bytes()
    frame = _read_rows(raw)
    dates = pd.DatetimeIndex(
        pd.to_datetime(frame["observation_date"], format="%Y-%m-%d")
    )
    if dates.hasnans or not dates.is_unique or not dates.is_monotonic_increasing:
        raise ValueError("Dates must be present, unique and strictly increasing")
    values = frame.set_index(dates)["SP500"]
    missing = values.isin(["", "."])
    prices = pd.to_numeric(values[~missing], errors="coerce").astype(float)
    invalid = ~np.isfinite(prices) | (prices <= 0)
    if invalid.any():
        raise ValueError(f"Invalid close on {prices.index[invalid][0].date()}")
    if len(prices) < 2:
        raise ValueError("At least two observed closes are required")
    return Snapshot(prices, dates[missing], hashlib.sha256(raw).hexdigest())


def log_returns(prices: pd.Series) -> pd.Series:
    """Compute decimal close-to-close log returns dated at the later close."""
    returns = np.log(prices / prices.shift(1)).iloc[1:]
    if not np.isfinite(returns).all():
        raise ValueError("Non-finite log return")
    return returns.rename("log_return")
