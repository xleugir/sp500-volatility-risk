"""Render shareable aggregate tables without any individual observations."""

NAMES = {"rf": "Random Forest", "xgb": "XGBoost"}
GROUPS = {
    "all": "All common origins",
    "every_fifth": "Every fifth origin, offset zero",
    "covid": "2020 shock window",
    "year_2022": "Calendar 2022",
    "stress": "Real-time stress",
    "normal": "Outside real-time stress",
    "unclassified": "Insufficient regime history",
}


def number(value: float | None) -> str:
    """Preserve small differences and make large floor effects readable."""
    return "NA" if value is None else f"{value:,.6f}"


def score_table(rows: dict) -> list[str]:
    """Show comparable units and conditional underestimation magnitude."""
    lines = [
        "| Model | QLIKE | MAE | RMSE | Below actual | Below (%) | Mean gap when below |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name, row in rows.items():
        lines.append(
            f"| {NAMES.get(name, name)} | {number(row['qlike'])} | {row['mae']:.4f} | "
            f"{row['rmse']:.4f} | {row['under_count']} | {row['under_pct']:.2f} | "
            f"{number(row['mean_shortfall_pp'])} |"
        )
    return lines


def render(report: dict) -> str:
    """Build Markdown from the evaluation summary, excluding daily data."""
    c = report["coverage"]
    s = report["settings"]
    lines = [
        "# Five-session forecast evaluation",
        "",
        f"Source SHA-256 `{report['sha256']}`.",
        "",
        (
            f"Each model supplied {c['common']:,} of {c['expected']:,} expected forecasts with zero missing. "
            f"The last {c['incomplete_tail']} targets are incomplete. Scores use {c['scored']:,} common origins "
            f"from {c['first']} to {c['last']}. Lower losses are better."
        ),
        "",
        (
            "QLIKE uses decimal variance. MAE, RMSE and the conditional gap use annualized volatility percentage points. "
            "Below actual counts strict underestimates. The conditional gap averages actual minus forecast only on those dates."
        ),
        "",
        (
            f"The retrospective shock window runs from {s['covid'][0]} to {s['covid'][1]} by origin. "
            f"Real-time stress means HV20 strictly above the prior {s['stress_quantile']:.0%} quantile "
            f"with at least {s['min_history']} past HV20 observations. Windows may overlap."
        ),
        "",
    ]
    for key, rows in report["scores"].items():
        if rows:
            lines += [
                f"## {GROUPS[key]} (N = {report['counts'][key]:,})",
                "",
                *score_table(rows),
                "",
            ]
    lines += [
        "## Relative gains on all common origins (%)",
        "",
        "Positive means lower loss than the reference. NA indicates a zero reference.",
        "",
        "| Reference | Model | QLIKE | MAE | RMSE |",
        "| --- | --- | ---: | ---: | ---: |",
    ]
    for ref in ("HV20", "GARCH"):
        for name, row in report["scores"]["all"].items():
            gains = " | ".join(
                number(row[f"{metric}_gain_vs_{ref}"])
                for metric in ("qlike", "mae", "rmse")
            )
            lines.append(f"| {ref} | {NAMES.get(name, name)} | {gains} |")
    lines += [
        "",
        "## Paired QLIKE differences",
        "",
        (
            f"Model minus GARCH. Circular block bootstrap, {s['replications']:,} draws, seed {s['seed']}. "
            "Negative differences favor the tree model. Percentile intervals are descriptive."
        ),
        "",
        "| Model | Block length | Mean difference | 2.5% | 97.5% |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for name, row in report["paired"].items():
        for block, (low, high) in row["intervals"].items():
            lines.append(
                f"| {NAMES[name]} | {block} | {number(row['mean'])} | {number(low)} | {number(high)} |"
            )
    lines += ["", "## Variance floor attribution", ""]
    for name, row in report["floor"].items():
        lines.append(
            f"- {NAMES[name]} had {row['count']} predictions at the floor, accounting for "
            f"{number(row['loss_share_pct'])}% of total QLIKE loss. All dates remain included."
        )
    return "\n".join(lines) + "\n"
