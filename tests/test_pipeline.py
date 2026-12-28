"""Offline acceptance checks for the documented CLI modes."""

import json
import sys
from pathlib import Path

import pytest

from volatility.dashboard import load_evidence
from volatility.run import main


def test_smoke_pipeline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Run real estimators in isolation without access to the private CSV."""
    config = Path("config.toml").read_bytes()
    monkeypatch.chdir(tmp_path)
    Path("config.toml").write_bytes(config)
    monkeypatch.setattr(sys, "argv", ["volatility.run", "--mode", "smoke"])
    main()
    report = json.loads(capsys.readouterr().out)
    assert report["snapshot"] == "synthetic"
    assert report["ml"]["refits_per_model"] == 2
    assert report["features"]["test_complete"] == report["evaluation"]["GARCH"]["n"]
    root = Path("artifacts")
    assert set(root.iterdir()) == {root / "smoke"}
    data = load_evidence(root / "smoke", report["sha256"])
    assert len(data.forecasts) == len(data.daily) + 5
    assert data.report["results"][0]["offsets"][0]["n"] == len(data.daily.iloc[::5])
    assert (Path(report["diagnostics"]) / "development.html").is_file()
    assert (Path(report["feature_directory"]) / "calendar.json").is_file()


def test_full_requires_source(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Never silently substitute synthetic results for a missing snapshot."""
    config = Path("config.toml").read_bytes()
    monkeypatch.chdir(tmp_path)
    Path("config.toml").write_bytes(config)
    monkeypatch.setattr(
        sys, "argv", ["volatility.run", "--mode", "full", "--data", "missing.csv"]
    )
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 2
    assert not Path("artifacts").exists()
