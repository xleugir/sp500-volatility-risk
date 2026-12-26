"""Synthetic, offline checks for the FRED data contract."""

import hashlib
import json
import math
import sys
from pathlib import Path

import pandas as pd
import pytest

from volatility.data import load_snapshot, log_returns
from volatility.run import main


def write_csv(folder: Path, rows: str) -> Path:
    """Create an isolated UTF-8 snapshot with a BOM."""
    path = folder / "sample.csv"
    path.write_text("observation_date,SP500\n" + rows, encoding="utf-8-sig")
    return path


def test_observed_sessions(tmp_path: Path) -> None:
    """A missing close must not create a zero return."""
    path = write_csv(
        tmp_path,
        "2024-01-05,100\n2024-01-08,\n2024-01-09,.\n2024-01-10,110\n2024-01-11,99\n",
    )
    original = path.read_bytes()
    sample = load_snapshot(path)
    assert sample.sha256 == hashlib.sha256(original).hexdigest()
    assert path.read_bytes() == original
    assert list(sample.missing.day) == [8, 9]
    assert sample.absent_weekdays().empty
    assert sample.long_gaps(4) == [("2024-01-05", "2024-01-10")]
    actual = log_returns(sample.prices)
    assert list(actual.index.day) == [10, 11]
    assert actual.tolist() == pytest.approx([math.log(1.1), math.log(0.9)])
    assert actual.sum() == pytest.approx(math.log(0.99))


@pytest.mark.parametrize(
    "price", ["0", "-1", "nan", "NA", "inf", "-inf", "1e999", "oops"]
)
def test_invalid_prices(tmp_path: Path, price: str) -> None:
    """Only empty strings and dots may stand for missing prices."""
    path = write_csv(tmp_path, f"2024-01-02,100\n2024-01-03,{price}\n2024-01-04,101")
    with pytest.raises(ValueError, match="Invalid close on 2024-01-03"):
        load_snapshot(path)


@pytest.mark.parametrize("day", ["2024-01-02", "2024-01-01", "2024-02-30", ""])
def test_invalid_date_even_without_price(tmp_path: Path, day: str) -> None:
    """Reject duplicate, unordered, impossible and empty dates before filtering."""
    path = write_csv(tmp_path, f"2024-01-02,100\n{day},.\n2024-03-01,101")
    with pytest.raises(ValueError):
        load_snapshot(path)


@pytest.mark.parametrize("row", ["2024-01-03", "2024-01-03,101,extra"])
def test_row_width(tmp_path: Path, row: str) -> None:
    """Distinguish malformed records from explicitly missing observations."""
    with pytest.raises(ValueError, match="line 3"):
        load_snapshot(write_csv(tmp_path, f"2024-01-02,100\n{row}\n2024-01-04,99"))


def test_schema(tmp_path: Path) -> None:
    """A different index or column order must not silently pass."""
    path = tmp_path / "other.csv"
    path.write_text("date,value\n2024-01-02,1\n2024-01-03,2")
    with pytest.raises(ValueError, match="columns"):
        load_snapshot(path)


@pytest.mark.parametrize("rows", ["", "2024-01-02,.\n2024-01-03,1"])
def test_too_short(tmp_path: Path, rows: str) -> None:
    """Require one computable return."""
    with pytest.raises(ValueError, match="two observed"):
        load_snapshot(write_csv(tmp_path, rows))


def test_future_price_invariance(tmp_path: Path) -> None:
    """Changing every later price cannot affect returns through the cutoff."""
    history = "2024-01-02,100\n2024-01-03,80\n"

    def compute(future: str) -> pd.Series:
        return log_returns(load_snapshot(write_csv(tmp_path, history + future)).prices)

    before = compute("2024-01-04,85\n2024-01-05,83")
    after = compute("2024-01-04,999\n2024-01-05,1")
    pd.testing.assert_series_equal(before.loc[:"2024-01-03"], after.loc[:"2024-01-03"])
    assert before.iloc[0] == pytest.approx(math.log(0.8))
    assert before.iloc[-1] != after.iloc[-1]


def test_alternate_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Report a different snapshot and an absent weekday without imposing counts."""
    path = write_csv(tmp_path, "2024-01-05,2\n2024-01-09,2")
    monkeypatch.setattr(sys, "argv", ["volatility.run", "--data", str(path)])
    main()
    report = json.loads(capsys.readouterr().out)
    assert report["snapshot"] == "different from reference"
    assert report["absent_weekdays"] == ["2024-01-08"]
    assert report["gaps_for_review"] == []
    assert report["missing_closes"] == 0
    assert report["log_returns"] == 1
