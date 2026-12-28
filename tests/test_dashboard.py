"""Exercise Streamlit with local synthetic evidence and no training."""

import json
import tomllib
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from volatility.dashboard import latest, load_evidence, ranking
from volatility.data import Snapshot
from volatility.evaluation import SOURCES, evaluate
from volatility.risk import run_risk

APP = Path("app.py").resolve()
DIGEST = "a" * 64


@pytest.fixture
def local(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Isolate all Streamlit reads from the developer's data."""
    config = Path("config.toml").read_text(encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    Path("config.toml").write_text(config, encoding="utf-8")
    return Path("artifacts")


@pytest.fixture
def evidence(local: Path) -> Path:
    """Use a distinct final forecast to detect accidental use of the last scored row."""
    config = tomllib.loads(Path("config.toml").read_text(encoding="utf-8"))
    start = config["validation"]["test_start"]
    dates = pd.bdate_range("2018-01-01", "2020-04-15")
    prices = pd.Series(np.exp(np.arange(len(dates)) * 0.01), index=dates)
    for source, names in SOURCES.items():
        folder = local / source / DIGEST
        folder.mkdir(parents=True)
        (folder / "summary.json").write_text(
            json.dumps({"sha256": DIGEST, "status": "complete"})
        )
        frame = pd.DataFrame(1e-4, index=prices.loc[start:].index, columns=names)
        frame.iloc[-1] = 4e-4
        frame.to_csv(folder / "forecasts.csv", index_label="origin")
    snap = Snapshot(prices, pd.DatetimeIndex([]), DIGEST)
    evaluate(snap, local, start, config["evaluation"])
    run_risk(snap, local, start, **config["risk"])
    return local


def test_missing_results(local: Path) -> None:
    """A fresh checkout should explain how to generate input files."""
    app = AppTest.from_file(str(APP), default_timeout=30).run()
    assert not app.exception and app.warning
    assert "--baselines --ml --evaluate --risk" in app.code[0].value
    assert not local.exists()


def test_separation(evidence: Path) -> None:
    """Check units, live origin separation and rejection of an interrupted run."""
    data = load_evidence(evidence, DIGEST)
    assert len(data.forecasts) == len(data.daily) + 5
    assert ranking(data.daily).qlike.max() == pytest.approx(0, abs=1e-10)
    assert latest(data, 0.99).iloc[0, 0] == pytest.approx(2 * np.sqrt(252))
    (evidence / "risk" / DIGEST / "summary.json").write_text('{"status":"incomplete"}')
    with pytest.raises(ValueError, match="Incomplete"):
        load_evidence(evidence, DIGEST)


def test_navigation(evidence: Path) -> None:
    """Interact with filters and all four pages without modifying local files."""
    before = {p: p.stat().st_mtime_ns for p in evidence.rglob("*") if p.is_file()}
    app = AppTest.from_file(str(APP), default_timeout=30).run()
    assert not app.exception and len(app.get("plotly_chart")) == 1
    n = int(app.metric[0].value)
    app.selectbox[1].select("Every fifth").run()
    assert int(app.metric[0].value) == (n + 4) // 5
    app.selectbox[1].select("2022").run()
    assert app.info and not app.exception
    app.segmented_control[0].set_value("Market risk").run()
    app.radio[0].set_value(0.99).run()
    app.selectbox[1].select(4).run()
    assert not app.exception and int(app.metric[0].value) == n // 5
    app.segmented_control[0].set_value("Drawdown").run()
    app.radio[0].set_value("test").run()
    assert not app.exception and app.metric[1].value == "2020-01-02"
    app.segmented_control[0].set_value("Latest close").run()
    assert not app.exception and "2020-04-15" in app.subheader[0].value
    assert len(app.dataframe[0].value) == 5
    assert before == {
        p: p.stat().st_mtime_ns for p in evidence.rglob("*") if p.is_file()
    }
