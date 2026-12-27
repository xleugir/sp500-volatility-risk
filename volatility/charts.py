"""Offline charts. Daily series stay inside the ignored artifacts directory."""

import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from volatility.data import Snapshot, log_returns
from volatility.diagnostics import diagnose

COLORS = {"returns": "#194970", "absolute": "#008477", "squared": "#c45620"}


def development_chart(r: pd.Series, report: dict) -> go.Figure:
    """Compare signed returns and amplitude dependence on the same calendar."""
    r = r.loc[r.index < pd.Timestamp(report["cutoff_exclusive"])]
    fig = make_subplots(
        rows=2,
        cols=1,
        vertical_spacing=0.18,
        subplot_titles=(
            "Daily log return (%)",
            "Sample autocorrelation by session lag",
        ),
    )
    fig.add_trace(
        go.Scatter(
            x=r.index,
            y=100 * r,
            name="Daily return",
            showlegend=False,
            line={"color": COLORS["returns"], "width": 1.2},
        ),
        row=1,
        col=1,
    )
    for key, color in COLORS.items():
        values = report["dependence"][key]["acf"]
        fig.add_trace(
            go.Bar(
                x=list(range(1, len(values) + 1)),
                y=values,
                marker_color=color,
                name={
                    "returns": "Return",
                    "absolute": "Absolute return",
                    "squared": "Squared return",
                }[key],
            ),
            row=2,
            col=1,
        )
    fig.update_xaxes(dtick=1, row=2, col=1)
    fig.update_layout(
        title=f"Development only · {r.index[0]:%Y-%m-%d} to {r.index[-1]:%Y-%m-%d} · {len(r)} returns",
        template="plotly_white",
        height=760,
        legend={"orientation": "h", "y": -0.1},
    )
    return fig


def retrospective_chart(r: pd.Series, cutoff: str) -> go.Figure:
    """Mark the holdout explicitly and keep full-history plots descriptive."""
    fig = go.Figure(
        go.Scatter(
            x=r.index,
            y=100 * r,
            name="Daily log return",
            line={"width": 1, "color": COLORS["returns"]},
        )
    )
    if r.index[-1] >= pd.Timestamp(cutoff):
        fig.add_vrect(
            x0=cutoff,
            x1=r.index[-1].date().isoformat(),
            fillcolor="#e8a34c",
            opacity=0.17,
            line_width=0,
            annotation_text="Held out from diagnostics",
            annotation_position="top left",
        )
    fig.update_layout(
        template="plotly_white",
        title=f"Retrospective only · {len(r)} returns · no model selection",
        yaxis_title="Daily log return (%)",
        xaxis_rangeslider_visible=True,
    )
    return fig


def save_diagnostics(
    snapshot: Snapshot, output: Path, cutoff: str, lags: list[int]
) -> None:
    """Persist statistical evidence and two self-contained interactive charts."""
    report = diagnose(snapshot.prices, cutoff, lags)
    report["source_sha256"] = snapshot.sha256
    payload = json.dumps(report, indent=2, allow_nan=False)
    r = log_returns(snapshot.prices)
    dev = development_chart(r, report)
    history = retrospective_chart(r, cutoff)
    output.mkdir(parents=True, exist_ok=True)
    (output / "development.json").write_text(payload, encoding="utf-8")
    dev.write_html(output / "development.html", include_plotlyjs=True)
    history.write_html(output / "retrospective.html", include_plotlyjs=True)
