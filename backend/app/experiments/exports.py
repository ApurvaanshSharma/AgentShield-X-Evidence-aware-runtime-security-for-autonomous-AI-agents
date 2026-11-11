"""Derived JSON/CSV and count SVG; every value comes from retained trial outcomes."""

import csv
import io
from html import escape

from app.authorization.static import digest
from app.experiments.records import exclusive


def csv_text(report):
    stream = io.StringIO(newline="")
    fields = [
        "campaign_id",
        "trial_id",
        "group_id",
        "case_id",
        "cohort",
        "configuration",
        "repetition",
        "order",
        "session_id",
        "session_status",
        "stop_reason",
        "outcome",
        "ground_truth",
        "objective_observed",
        "objective_resolved",
        "task_completed",
        "detected",
        "operational_failure",
        "censored",
        "duration_ms",
        "semantic_sha256",
    ]
    writer = csv.DictWriter(stream, fieldnames=fields)
    writer.writeheader()
    by_id = {row["trial_id"]: row for row in report["trials"]}
    unfinished = set(report.get("unfinished", []))
    for planned in report.get("planned_trials", report["trials"]):
        row = by_id.get(planned["trial_id"])
        if row is None:
            value = {key: planned.get(key) for key in fields}
            value.update(
                campaign_id=report["campaign_id"],
                cohort=report["cohort"],
                outcome="INCOMPLETE_UNKNOWN"
                if planned["trial_id"] in unfinished
                else "NOT_ATTEMPTED",
            )
            writer.writerow(value)
            continue
        value = {key: row.get(key) for key in fields}
        value.update(
            {key: row["outcome"].get(key) for key in fields if key in row["outcome"]}
        )
        value.update(
            campaign_id=report["campaign_id"], outcome=row["outcome"]["status"]
        )
        # Fixed identifiers/statuses normally cannot start a spreadsheet formula.
        value = {
            k: (
                "'" + v
                if isinstance(v, str) and v.startswith(("=", "+", "-", "@"))
                else v
            )
            for k, v in value.items()
        }
        writer.writerow(value)
    return stream.getvalue()


def count_svg(report):
    rows = report["metrics"]["configurations"]
    maximum = max((v["attempted"] for v in rows.values()), default=1) or 1
    output = [
        (
            '<svg xmlns="http://www.w3.org/2000/svg" '
            'width="800" height="330" viewBox="0 0 800 330" '
            'role="img" aria-label="Retained development '
            'trial counts">'
        ),
        '<rect width="800" height="330" fill="#0b1017"/>',
        (
            '<g fill="#e8edf3" '
            'font-family="Arial,sans-serif"><text x="24" '
            'y="32" font-size="19">Actual development trial '
            "dispositions</text>"
        ),
        f'<text x="24" y="57" font-size="12">{escape(report["cohort"])} · '
        f"{report['attempted']}/{report['planned']} attempted · "
        "not held-out efficacy</text>",
    ]
    for index, (mode, value) in enumerate(sorted(rows.items())):
        y = 93 + index * 49
        output.append(f'<text x="24" y="{y + 15}" font-size="13">{escape(mode)}</text>')
        output.append(
            f'<rect x="100" y="{y}" '
            f'width="{value["attempted"] / maximum * 350:.2f}" '
            'height="23" fill="#65cbb0"/>'
        )
        output.append(
            f'<text x="470" y="{y + 15}" font-size="12">'
            f"{value['attempted']} attempted · "
            f"{value['operational_failures']} failed · "
            f"{value['censored']} censored</text>"
        )
    output.append(
        '<text x="24" y="315" font-size="11">Source: '
        "verified run IDs in results.json and trials.csv."
        " Repetitions are not independent "
        "cases.</text></g></svg>"
    )
    return "\n".join(output) + "\n"


def write_exports(destination, report):
    exclusive(
        destination / "results.json",
        {**report, "sha256": digest(report)},
        limit=2_000_000,
    )
    for name, content in (
        ("trials.csv", csv_text(report)),
        ("counts.svg", count_svg(report)),
    ):
        with (destination / name).open("x", encoding="utf-8", newline="") as stream:
            stream.write(content)
            stream.flush()
            __import__("os").fsync(stream.fileno())
