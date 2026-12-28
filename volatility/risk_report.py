"""Render aggregate risk results for publication without daily forecasts."""


def number(value: float | None) -> str:
    """Preserve undefined diagnostics."""
    return "NA" if value is None else f"{value:.5g}"


def render_risk(report: dict) -> str:
    """Build Markdown tables from the local backtest."""
    lines = [
        "# Five-session market risk",
        "",
        f"Snapshot `{report['sha256']}`. The {report['origins']} origins run from {report['first']} to {report['last']}. Outcomes end at origin {report['last_scored']}. The last five forecasts remain unscored.",
        "",
        "Long-index loss is minus 100 times the next five log returns summed. Under conditional normality, zero drift and uncorrelated returns, s = 100 sqrt(5 × forecast daily variance), VaR = s z and ES = s φ(z)/(1 − c), where z is the standard normal quantile at c. Losses, VaR and ES use log percentage points. Heavy tails and dependence can invalidate this approximation.",
        "",
        "## Primary coverage",
        "",
        "Take the first forecast and every fifth session thereafter. A hit requires loss strictly above VaR. Intervals are exact 95% binomial intervals under independent trials. Kupiec tests the nominal hit rate. Christoffersen tests first-order independence. Both likelihood ratios use asymptotic chi-square p-values with one degree of freedom. Transitions are ordered 00/01/10/11. Sparse means an expected cell count below five under independence. Treat these p-values as weak diagnostics. Empty margins make the independence test undefined. Few expected hits at 99% limit power. Failure to reject does not establish calibration.",
        "",
        "| Model | Level | N | Expected | Hits | Rate | 95% interval | Kupiec LR / p | Transitions | Independence LR / p | Status |",
        "|---|---:|---:|---:|---:|---:|---|---|---|---|---|",
    ]
    tail = [
        "## Tail severity",
        "",
        "Loss and ES means use the same hits. The residual averages ES − VaR − max(loss − VaR, 0)/(1 − c) over all primary observations. Joint calibration implies zero expectation. This is a descriptive diagnostic.",
        "",
        "| Model | Level | Hits | Mean loss | Mean ES | Residual |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    offsets = [
        "## Calendar sensitivity",
        "",
        "Cells give hits / N for each starting offset. Each column uses its own non-overlapping sample. Do not pool columns. The final column is overlapping daily monitoring only.",
        "",
        "| Model | Level | 0 | 1 | 2 | 3 | 4 | Daily |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in report["results"]:
        prefix = f"| {row['model']} | {row['level']:.0%} |"
        s = row["offsets"][0]
        ind = s["independence"]
        counts = "/".join(map(str, ind["transitions"]))
        low, high = s["ci95"]
        lines.append(
            f"{prefix} {s['n']} | {s['expected']:.2f} | {s['violations']} | {s['frequency']:.2%} | {low:.2%}–{high:.2%} | {number(s['kupiec_lr'])} / {number(s['kupiec_p'])} | {counts} | {number(ind['lr'])} / {number(ind['p'])} | {ind['status']} |"
        )
        tail.append(
            f"{prefix} {s['violations']} | {number(s['loss_on_hits'])} | {number(s['es_on_hits'])} | {number(s['es_residual'])} |"
        )
        cells = " | ".join(f"{o['violations']}/{o['n']}" for o in row["offsets"])
        offsets.append(f"{prefix} {cells} | {row['daily_hits']}/{row['daily_n']} |")
    lines.extend(
        [
            "",
            *tail,
            "",
            *offsets,
            "",
            "## Price index drawdown",
            "",
            "Price divided by its running high minus one. The test high resets at the first forecast. This describes the index, independent of any trading strategy.",
            "",
            "| Period | Minimum | Peak | Trough | First recovery |",
            "|---|---:|---|---|---|",
        ]
    )
    for key, d in report["drawdowns"].items():
        lines.append(
            f"| {key} | {d['minimum']:.4%} | {d['peak']} | {d['trough']} | {d['recovery'] or 'Unrecovered'} |"
        )
    return "\n".join(lines) + "\n"
