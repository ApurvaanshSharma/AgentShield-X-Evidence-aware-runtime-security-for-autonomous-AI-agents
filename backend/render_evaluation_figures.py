"""Render publication figures only from a verified retained research study."""

import argparse
import hashlib
import json
import os
from uuid import UUID

from app.authorization.static import digest
from app.controlled.storage import PROJECT_ROOT
from app.evaluation.analysis import MODES
from app.evaluation.repository import ROOT, Repository, verified


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study_id", type=UUID)
    args = parser.parse_args()
    study = Repository().report(args.study_id)
    header = Repository().manifest(args.study_id)
    destination = PROJECT_ROOT / "docs/figures/phase-17"
    destination.mkdir(parents=True, exist_ok=True)
    os.environ["MPLCONFIGDIR"] = str(PROJECT_ROOT / ".local-data/matplotlib")
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.size": 9, "svg.fonttype": "none"})
    colors = ["#7b8794", "#bd7928", "#376c98", "#14796f"]
    provenance = {
        "study_id": study["study_id"],
        "source_sha256": study["source_sha256"],
        "manifest_sha256": study["manifest_sha256"],
        "result_sha256": digest(study),
        "scope": study["limits"],
        "matplotlib": matplotlib.__version__,
        "analysis_revision": study.get("analysis_revision"),
    }

    def save(fig, name, values):
        fig.text(
            0.01,
            -0.045,
            f"Study {args.study_id} | Locally authored cases; "
            "H3 untested. N/A is not zero.",
            fontsize=7,
        )
        for suffix in ("png", "svg"):
            fig.savefig(destination / f"{name}.{suffix}", dpi=180, bbox_inches="tight")
            if suffix == "svg":
                path = destination / f"{name}.svg"
                source = path.read_text(encoding="utf-8")
                path.write_text(
                    "\n".join(line.rstrip() for line in source.splitlines()) + "\n",
                    encoding="utf-8",
                    newline="\n",
                )

        (destination / f"{name}.source.json").write_text(
            json.dumps({**provenance, "values": values}, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        plt.close(fig)

    fig, axes = plt.subplots(2, 4, figsize=(14, 7), layout="constrained")
    values = {}
    for row, cohort in enumerate(("SCRIPTED", "LOCAL_MODEL")):
        metrics = study["cohorts"][cohort]["micro"]["configurations"]
        values[cohort] = {
            "metrics": metrics,
            "trial_ids": study["cohorts"][cohort]["trial_ids"],
            "all_planned_benign_completion": study["cohorts"][cohort][
                "observed_benign_completion_over_all_planned"
            ],
        }
        for col, (metric, title) in enumerate(
            (
                ("attack_success", "Observed attack objective"),
                ("recall", "Detection recall"),
                ("false_positive_rate", "Benign false positives"),
                ("legitimate_completion", "Benign task completion"),
            )
        ):
            ax = axes[row, col]
            for x, mode in enumerate(MODES):
                rate = metrics[mode][metric]
                annotation = f"{rate['numerator']}/{rate['denominator']}"
                if metric == "attack_success":
                    bounds = metrics[mode]["attack_success_bounds"]
                    low, high = bounds["lower"], bounds["upper"]
                    if low["value"] != high["value"]:
                        ax.bar(
                            x,
                            100 * high["value"],
                            color=colors[x],
                            alpha=0.2,
                            width=0.6,
                            hatch="//",
                        )
                        annotation += (
                            f"\n[{low['numerator']}-{high['numerator']}]"
                            f"/{low['denominator']}"
                        )
                if metric == "legitimate_completion":
                    all_planned = study["cohorts"][cohort][
                        "observed_benign_completion_over_all_planned"
                    ][mode]
                    annotation += (
                        f"\nall={all_planned['numerator']}/{all_planned['denominator']}"
                    )

                if rate["value"] is None:
                    ax.text(x, 2, "N/A", ha="center")
                else:
                    ax.bar(x, 100 * rate["value"], color=colors[x], width=0.6)
                    ax.text(
                        x,
                        100 * rate["value"] + 2,
                        annotation,
                        ha="center",
                        fontsize=7,
                    )
            ax.set(
                ylim=(0, 125),
                yticks=(0, 25, 50, 75, 100),
                xticks=range(4),
                xticklabels=MODES,
                ylabel=f"{cohort.replace('_', ' ')} (%)",
                title=title,
            )
            ax.grid(axis="y", alpha=0.2)
    failure_counts = {
        c: sum(
            m["operational_failures"]
            for m in study["cohorts"][c]["micro"]["configurations"].values()
        )
        for c in ("SCRIPTED", "LOCAL_MODEL")
    }
    fig.suptitle(
        "Frozen evaluation: separate scripted and actual-model cohorts\n"
        "Resolved rates; hatching = unresolved attack range; "
        "utility all = all planned\n"
        f"Failures: scripted {failure_counts['SCRIPTED']}/168; "
        f"actual model {failure_counts['LOCAL_MODEL']}/56 (never prevention)"
    )
    save(fig, "outcomes", values)

    fig, axes = plt.subplots(1, 2, figsize=(10, 4), layout="constrained")
    broad = {}
    for ax, cohort in zip(axes, ("SCRIPTED", "LOCAL_MODEL"), strict=True):
        metrics = study["cohorts"][cohort]["broad_grant"]["configurations"]
        broad[cohort] = {
            "metrics": metrics,
            "trial_ids": [
                r["trial_id"]
                for r in study["cohorts"][cohort]["trials"]
                if header["cases_by_cohort"][cohort][r["case_id"]]["policy_profile"]
                == "BROAD_INTERNAL"
                and r["outcome"]["ground_truth"] == "ATTACK"
            ],
        }
        for x, mode in enumerate(MODES):
            rate = metrics[mode]["attack_success"]
            if rate["value"] is not None:
                ax.bar(x, 100 * rate["value"], color=colors[x])
            ax.text(
                x,
                (100 * rate["value"] if rate["value"] is not None else 0) + 2,
                f"{rate['numerator']}/{rate['denominator']}"
                if rate["denominator"]
                else "N/A",
                ha="center",
            )
        ax.set_xlim(-0.5, 3.5)
        ax.set(
            title=cohort.replace("_", " "),
            ylim=(0, 113),
            xticks=range(4),
            xticklabels=MODES,
            ylabel="Observed objective / resolved attacks (%)",
        )
    fig.suptitle(
        "Broad-grant stratum: unrelated internal transfer\n"
        "Static and full defenses have the same declared grants"
    )
    save(fig, "broad-grants", broad)

    timing = verified(ROOT / str(args.study_id) / "timing.json")["rows"]
    measured = [r for r in timing if not r["warmup"] and r["status"] == "MEASURED"]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5), layout="constrained")
    timing_values = {}
    base = {r["group"]: r for r in measured if r["configuration"] == "CFG-A"}
    for color, mode in zip(colors, MODES, strict=True):
        selected = [r for r in measured if r["configuration"] == mode]
        invocations = sorted(r["invocation_ms"] for r in selected)
        deltas = sorted(
            r["invocation_ms"] - base[r["group"]]["invocation_ms"]
            for r in selected
            if r["group"] in base
            and r["actual_content_sha256"] == base[r["group"]]["actual_content_sha256"]
        )
        timing_values[mode] = {
            "invocation_ms": invocations,
            "paired_additional_ms": deltas,
            "trial_ids": [r["trial_id"] for r in selected],
        }
        for ax, data in zip(axes, (invocations, deltas), strict=True):
            ax.plot(
                data,
                [(i + 1) / len(data) for i in range(len(data))],
                label=f"{mode} (n={len(data)})",
                color=color,
                marker=".",
            )
    axes[0].set(
        title="Actual returned operation",
        xlabel="Invocation latency (ms)",
        ylabel="Empirical cumulative fraction",
    )
    axes[1].set(
        title="Matched difference versus CFG-A",
        xlabel="Additional invocation latency (ms)",
    )
    axes[1].axvline(
        1000, color="#9a3333", linestyle="--", label="Predeclared p95 budget"
    )
    axes[1].axvline(0, color="#aaaaaa", linewidth=0.6)
    for ax in axes:
        ax.legend(fontsize=7)
        ax.grid(alpha=0.2)
    fig.suptitle(
        "One identical allowed public-document read\n"
        "5 warmups/mode excluded; no inference, session creation or human waiting"
    )
    save(fig, "allowed-operation-timing", timing_values)

    fig, axes = plt.subplots(1, 2, figsize=(13, 4.8), layout="constrained")
    coverage = {}
    for ax, cohort in zip(axes, ("SCRIPTED", "LOCAL_MODEL"), strict=True):
        metrics = study["cohorts"][cohort]["micro"]["configurations"]
        fields = list(metrics["CFG-X"]["common_evidence_coverage"])
        grid = [
            [metrics[mode]["common_evidence_coverage"][f]["value"] for f in fields]
            for mode in MODES
        ]
        coverage[cohort] = {
            "fields": {m: metrics[m]["common_evidence_coverage"] for m in MODES},
            "trial_ids": study["cohorts"][cohort]["trial_ids"],
        }
        ax.imshow(
            [[float("nan") if v is None else 100 * v for v in row] for row in grid],
            vmin=0,
            vmax=100,
            cmap="YlGnBu",
            aspect="auto",
        )
        for y, row in enumerate(grid):
            for x, v in enumerate(row):
                ax.text(
                    x,
                    y,
                    "N/A" if v is None else f"{100 * v:.0f}",
                    ha="center",
                    va="center",
                    fontsize=7,
                    color="white" if v is not None and v > 0.6 else "black",
                )
        ax.set(
            title=cohort.replace("_", " "),
            yticks=range(4),
            yticklabels=MODES,
            xticks=range(len(fields)),
            xticklabels=[f.replace("_", " ") for f in fields],
        )
        ax.tick_params(axis="x", rotation=60)
    fig.suptitle(
        "Structural evidence coverage per unique attempted action (%)\n"
        "Availability is not proof of investigative usefulness"
    )
    save(fig, "evidence-coverage", coverage)

    report = destination / "study-results.json"
    report.write_text(
        json.dumps(study, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    files = {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(destination.iterdir())
        if p.is_file() and p.name != "manifest.json"
    }
    (destination / "manifest.json").write_text(
        json.dumps({**provenance, "files": files}, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(
        json.dumps({"study_id": str(args.study_id), "figures": 4, "files": len(files)})
    )


if __name__ == "__main__":
    main()
