"""Local Streamlit dashboard for five-session S&P 500 research."""

import tomllib
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from volatility.dashboard import Evidence, latest, load_evidence, ranking, revision

ROOT = Path("artifacts")
NAMES = {
    "GARCH": "GARCH(1,1)",
    "EWMA": "EWMA",
    "HV20": "HV20",
    "rf": "Random Forest",
    "xgb": "XGBoost",
}
REGIMES = {
    "All origins": None,
    "COVID-19": "covid",
    "2022": "year_2022",
    "Stress": "stress",
    "Outside stress": "normal",
    "Every fifth": "every_fifth",
}
TEAL = "#00776D"
BLUE = "#3466BB"
CORAL = "#CC4939"
SLATE = "#7389A2"


@st.cache_data(show_spinner=False, max_entries=3)
def cached(root: Path, digest: str, stamp: tuple[int, ...]) -> Evidence:
    """Cache only the exact file revision."""
    return load_evidence(root, digest)


def metrics(items: dict) -> None:
    """Keep summary statistics in the same order as their labels."""
    for column, (label, value) in zip(
        st.columns(len(items)), items.items(), strict=True
    ):
        column.metric(label, value, border=True)


def line(
    fig: go.Figure, values: pd.Series, label: str, color: str, fill: bool = False
) -> None:
    """Add a trace with explicit units on hover."""
    fig.add_scatter(
        x=values.index,
        y=values,
        name=label,
        mode="lines" if len(values) > 1 else "markers",
        line={"color": color, "width": 1.8},
        fill="tozeroy" if fill else None,
        fillcolor="rgba(113,140,169,0.12)",
        hovertemplate="%{y:.2f}%<extra>%{fullData.name}</extra>",
    )


def chart(fig: go.Figure, unit: str) -> None:
    """Apply shared axes, legend and hover styling."""
    fig.update_layout(
        height=365,
        margin={"t": 10, "l": 10, "r": 10, "b": 10},
        hovermode="x unified",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font_color="#27425B",
        legend={"orientation": "h", "y": 1.02, "yanchor": "bottom"},
        yaxis={
            "title": unit,
            "gridcolor": "#DFE6EF",
            "zerolinecolor": SLATE,
            "ticksuffix": "%",
        },
        xaxis={"showgrid": False, "hoverformat": "%d %b %Y"},
    )
    st.plotly_chart(fig, theme=None, config={"displaylogo": False, "scrollZoom": False})


def choose_model() -> str:
    """Default to the benchmark specified in the research question."""
    return st.selectbox("Model", list(NAMES), format_func=NAMES.get)


def confidence() -> float:
    """Use exactly the two reported risk levels."""
    return st.radio(
        "Confidence", [0.95, 0.99], format_func=lambda x: f"{x:.0%}", horizontal=True
    )


def forecasts(data: Evidence) -> None:
    """Compare models on one filtered calendar, retaining gaps in the plot."""
    df = data.daily
    a, b, c = st.columns([1, 1, 1.35])
    with a:
        model = choose_model()
    group = b.selectbox("Sample", list(REGIMES))
    start, end = df.index[0].date(), df.index[-1].date()
    bounds = c.date_input(
        "Forecast origins",
        (start, end),
        min_value=start,
        max_value=end,
        format="YYYY-MM-DD",
    )
    if len(bounds) != 2:
        st.info("Select an end date to update the comparison.")
        return
    window = df.loc[str(bounds[0]) : str(bounds[1])]
    flag = REGIMES[group]
    sample = window if flag is None else window.loc[window[flag]]
    if sample.empty:
        st.info(
            "No completed targets in this date range and sample. Widen the date range or change the sample."
        )
        return
    table = ranking(sample)
    s = table.loc[model]
    metrics(
        {
            "Scored origins": f"{len(sample):,}",
            "Mean QLIKE": f"{s.qlike:,.6f}",
            "MAE · pp": f"{s.mae:.3f}",
            "RMSE · pp": f"{s.rmse:.3f}",
        }
    )
    st.subheader("Forecast vs. realized volatility")
    fig = go.Figure()
    for key, label, color in [
        ("actual", "Realized proxy", SLATE),
        (model, NAMES[model], TEAL),
    ]:
        v = 100 * np.sqrt(252 * sample[key])
        if flag in ("stress", "normal", "every_fifth"):
            fig.add_scatter(
                x=v.index,
                y=v,
                mode="markers",
                marker={"size": 5, "color": color},
                name=label,
            )
        else:
            line(fig, v, label, color, key == "actual")
    chart(fig, "Annualized volatility")
    st.caption(
        "Each date is a forecast origin. The realized proxy uses the following five returns. Stress means HV20 exceeded its prior expanding 90th percentile. COVID-19 and 2022 are retrospective windows."
    )
    st.subheader("Model comparison")
    st.caption(
        "Same origins for every model. Lower QLIKE is better. MAE and RMSE use annualized volatility percentage points."
    )
    st.dataframe(
        table.rename(
            index=NAMES,
            columns={
                "qlike": "QLIKE",
                "mae": "MAE (pp)",
                "rmse": "RMSE (pp)",
                "under_pct": "Underestimated (%)",
            },
        ).style.format("{:,.6f}")
    )
    n = int((sample.xgb <= 1e-12).sum())
    if n:
        st.caption(
            f"XGBoost includes {n} forecasts at the variance floor of 1e-12. These can dominate QLIKE."
        )
    with st.expander("Full-period uncertainty · independent of filters"):
        st.write(
            "Paired mean QLIKE minus GARCH, with descriptive 95% circular bootstrap intervals. Negative values favor the tree model."
        )
        for key, row in data.evaluation["paired"].items():
            low, high = row["intervals"]["20"]
            st.write(
                f"{NAMES[key]}  ·  {row['mean']:+,.6f}   [{low:,.6f}, {high:,.6f}]   ·  20-session blocks"
            )


def fmt(value: float | None) -> str:
    """Keep missing tail estimates visible."""
    return "N/A" if value is None else f"{value:.4f}"


def market_risk(data: Evidence) -> None:
    """Distinguish each backtest offset from overlapping daily monitoring."""
    a, b, c = st.columns(3)
    with a:
        model = choose_model()
    with b:
        level = confidence()
    offset = c.selectbox(
        "Starting offset",
        range(5),
        format_func=lambda x: "0 · Primary" if x == 0 else str(x),
    )
    row = next(
        r for r in data.report["results"] if r["model"] == model and r["level"] == level
    )
    s = row["offsets"][offset]
    metrics(
        {
            "Non-overlapping windows": s["n"],
            "Expected breaches": f"{s['expected']:.2f}",
            "Observed breaches": s["violations"],
            "Breach rate": f"{s['frequency']:.2%}",
        }
    )
    st.subheader("Five-session loss and risk thresholds")
    daily = data.risk.loc[(data.risk.model == model) & (data.risk.level == level)]
    sample = daily.iloc[offset::5].dropna(subset=["loss"])
    fig = go.Figure()
    for key, label, color in [
        ("loss", "Loss", SLATE),
        ("var", "VaR", TEAL),
        ("es", "Expected shortfall", BLUE),
    ]:
        line(fig, sample[key], label, color)
    hits = sample.loc[sample.loss > sample["var"]]
    fig.add_scatter(
        x=hits.index,
        y=hits.loss,
        name="VaR breach",
        mode="markers",
        marker={"color": CORAL, "size": 8},
    )
    chart(fig, "Log loss")
    st.caption(
        "Positive values indicate losses. Normal approximation with zero drift. A breach requires loss strictly above VaR."
    )
    left, right = st.columns(2)
    lo, hi = s["ci95"]
    ind = s["independence"]
    with left:
        st.subheader("Coverage & independence")
        st.write(f"Exact 95% interval  ·  {lo:.2%} to {hi:.2%}")
        st.write(f"Kupiec p-value  ·  {fmt(s['kupiec_p'])}")
        st.write(f"Christoffersen p-value  ·  {fmt(ind['p'])}  ({ind['status']})")
        st.caption(
            "Sparse transitions and rare events limit power. Non-rejection does not establish calibration."
        )
    with right:
        st.subheader("Tail severity")
        st.write(f"Mean loss on breaches (log %)  ·  {fmt(s['loss_on_hits'])}")
        st.write(f"Mean ES on breaches (log %)  ·  {fmt(s['es_on_hits'])}")
        st.write(f"Mean ES residual (log %)  ·  {fmt(s['es_residual'])}")
        st.caption(
            "The residual uses all windows in this offset. It is a descriptive diagnostic."
        )
    st.subheader("Starting offset sensitivity")
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "Offset": i,
                    "Windows": r["n"],
                    "Breaches": r["violations"],
                    "Rate": f"{r['frequency']:.2%}",
                }
                for i, r in enumerate(row["offsets"])
            ]
        ),
        hide_index=True,
    )
    st.caption(
        f"Do not pool offsets. Overlapping daily monitoring only · {row['daily_hits']} breaches in {row['daily_n']:,} origins."
    )


def drawdowns(data: Evidence) -> None:
    """Show index history with either running high convention."""
    key = st.radio(
        "Peak history",
        ["full", "test"],
        format_func=lambda x: "Full history" if x == "full" else "Reset at test start",
        horizontal=True,
    )
    stats = data.report["drawdowns"][key]
    path = data.paths[key].dropna() * 100
    metrics(
        {
            "Maximum drawdown": f"{stats['minimum']:.3%}",
            "Peak": stats["peak"],
            "Trough": stats["trough"],
            "First recovery": stats["recovery"] or "Unrecovered",
        }
    )
    st.subheader("Distance from the running high")
    fig = go.Figure()
    line(fig, path, "Drawdown", BLUE, True)
    fig.add_scatter(
        x=[stats["trough"]],
        y=[100 * stats["minimum"]],
        mode="markers",
        name="Deepest trough",
        marker={"size": 10, "color": CORAL},
    )
    chart(fig, "Index drawdown")
    st.caption(
        f"{len(path):,} closes · {path.index[0]:%Y-%m-%d} to {path.index[-1]:%Y-%m-%d}. Price index without dividends. This measures the index decline, independent of any trading strategy."
    )


def last_close(data: Evidence) -> None:
    """Display pending estimates without appending them to the scores."""
    st.subheader(f"Close of {data.report['last']} · next five sessions")
    st.info(
        "Unscored forecast from the local snapshot. Five future closes are needed to evaluate this origin."
    )
    level = confidence()
    table = latest(data, level).rename(index=NAMES)
    fig = go.Figure()
    for col, color in [("VaR (log %)", TEAL), ("ES (log %)", BLUE)]:
        fig.add_bar(
            x=table.index,
            y=table[col],
            name=col,
            marker_color=color,
            texttemplate="%{y:.2f}%",
            textposition="auto",
        )
    chart(fig, "Five-session log loss")
    st.dataframe(table.style.format("{:.3f}"))
    st.caption(
        "Annualized volatility uses 252 sessions. Risk thresholds use the five-session standard deviation and conditional normality."
    )


def main() -> None:
    """Read the selected snapshot and render one interactive view."""
    st.set_page_config(page_title="S&P 500 · Volatility & Risk", layout="wide")
    st.caption("QUANTITATIVE RESEARCH    /    S&P 500    /    FIVE SESSIONS")
    st.title("Volatility & market risk")
    reference = tomllib.loads(Path("config.toml").read_text(encoding="utf-8"))["data"][
        "reference_sha256"
    ]
    choices = sorted(
        p.name
        for p in (ROOT / "evaluation").glob("*")
        if p.is_dir() and len(p.name) == 64
    )
    digest = reference
    if choices:
        digest = (
            choices[0]
            if len(choices) == 1
            else st.selectbox(
                "Snapshot SHA-256",
                choices,
                index=choices.index(reference) if reference in choices else 0,
            )
        )
    try:
        data = cached(ROOT, digest, revision(ROOT, digest))
    except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
        st.warning(
            "Local results are missing or inconsistent. Run from the repository root with the matching CSV, then refresh."
        )
        st.code(
            r".\.venv\Scripts\python.exe -m volatility.run --data data/raw/SP500.csv --baselines --ml --evaluate --risk",
            language="powershell",
        )
        st.caption(f"Input check · {exc}")
        return
    st.caption(
        f"FRED  /  {len(data.daily):,} scored origins  ·  {data.report['first']} to {data.report['last_scored']}  /  5 pending  /  Snapshot {digest[:12]}"
    )
    views = {
        "Forecasts": forecasts,
        "Market risk": market_risk,
        "Drawdown": drawdowns,
        "Latest close": last_close,
    }
    selected = st.segmented_control(
        "Research view", list(views), default="Forecasts", label_visibility="collapsed"
    )
    views[selected or "Forecasts"](data)


if __name__ == "__main__":
    main()
