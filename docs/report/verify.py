"""Read-only report checks using Python 3.14 and retained public evidence."""

import hashlib
import importlib.util
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
ART = ROOT / "docs/artifacts"
HERE = Path(__file__).resolve().parent
NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}

if not __debug__:
    raise SystemExit("Run without -O: report integrity checks must remain active.")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(data):
    try:
        data = data.decode("utf-8").replace("\r\n", "\n").encode("utf-8")
    except UnicodeDecodeError:
        pass
    return hashlib.sha256(data).hexdigest()


def check_table(manuscript, claims):
    """Compare every numeric table cell with per-trial reaggregation."""
    rows = re.findall(
        r"^\| (CFG-[ABCX]) \| (\d+/\d+) \| (\d+/\d+) \| ([\d ]+) \|$", manuscript, re.M
    )
    assert len(rows) == 4
    for mode, objective, benign, confusion in rows:
        record = claims["cohorts"]["SCRIPTED"]["modes"][mode]
        for supplied, key in (
            (objective, "attack_success"),
            (benign, "benign_completion_all_planned"),
        ):
            assert (
                supplied == f"{record[key]['numerator']}/{record[key]['denominator']}"
            )
        assert list(map(int, confusion.split())) == [
            record["confusion"][k] for k in ("TP", "FN", "FP", "TN")
        ]


def verify():
    spec = importlib.util.spec_from_file_location(
        "research_checks", ROOT / "docs/research/verify.py"
    )
    research = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(research)
    frozen = read(ART / "phase-20-frozen-inputs.json")["files"]
    for name, expected in frozen.items():
        assert digest((ROOT / name).read_bytes()) == expected, name
    # The accepted review evolved only to record the student's acceptance.
    # Preserve its old manifest and source-book snapshot as historical evidence.
    old_docs = read(ART / "phase-20-document-manifest.json")["files"]
    deltas = []
    for name, expected in old_docs.items():
        if digest((ROOT / name).read_bytes()) != expected:
            deltas.append(name)
    assert deltas == ["docs/phase-20-review.md"], deltas
    baseline = read(ART / "phase-21-inputs.json")
    for name, expected in baseline["files"].items():
        assert digest((ROOT / name).read_bytes()) == expected, name
    assert baseline["acceptance_checkpoint"].startswith("af37de4")
    claims = research.claims()
    assert claims == read(ART / "phase-20-claims.json")
    assert research.api_inventory() == read(ART / "phase-20-api-inventory.json")
    manuscript = (HERE / "manuscript.md").read_text(encoding="utf-8")
    headings = re.findall(r"^## (\d+) (.+)$", manuscript, re.M)
    required = [
        "Abstract",
        "Introduction",
        "Problem Statement",
        "Objectives",
        "Literature Review",
        "Methodology",
        "System Architecture",
        "Implementation",
        "Attack Scenarios",
        "Experimental Design",
        "Results",
        "Discussion",
        "Limitations",
        "Future Work",
        "Conclusion",
        "References",
    ]
    assert headings == [(str(i + 1), title) for i, title in enumerate(required)]
    check_table(manuscript, claims)
    references = read(HERE / "claim-map.json")
    bibliography = manuscript.split("## 16 References\n", 1)[1]
    assert re.findall(r"^\[(\d+)\] ", bibliography, re.M) == list(
        map(str, range(1, 16))
    )
    assert set(
        map(int, re.findall(r"\[(\d+)\]", manuscript.split("## 16 References")[0]))
    ) == set(range(1, 16))
    for number, url in references["external_reference_urls"].items():
        entry = next(
            p.strip()
            for p in bibliography.split("\n\n")
            if p.strip().startswith(f"[{number}] ")
        )
        assert url in entry
    for paths in references["local_reference_inputs"].values():
        for name in paths:
            assert (ROOT / name).is_file(), name
    for needed in (
        "32 operational failures",
        "407 actual returns",
        "0/7 to 2/7",
        "1/7 over all planned",
        "NOT_SUPPORTED",
        "INCONCLUSIVE_UNRESOLVED",
        "UNTESTED_BY_STUDENT_CHOICE",
        "53 HIGH",
        "zero CRITICAL",
        "NOT_RUN",
        f"{claims['timing']['CFG-X']['paired_additional_p95_ms']:.2f} ms",
    ):
        assert needed in manuscript, needed
    witness = read(HERE / "figures/values.json")
    assert witness["source_sha256_lf"] == digest(
        (ROOT / witness["source"]).read_bytes()
    )
    scripted = claims["cohorts"]["SCRIPTED"]["modes"]
    assert witness["scripted"]["objectives"] == [
        scripted[m]["attack_success"]["numerator"] for m in witness["scripted"]["modes"]
    ]
    assert witness["scripted"]["benign_completion"] == [
        scripted[m]["benign_completion_all_planned"]["numerator"]
        for m in witness["scripted"]["modes"]
    ]
    assert witness["timing"]["paired_additional_p95_ms"] == [
        claims["timing"][m]["paired_additional_p95_ms"]
        for m in witness["timing"]["modes"]
    ]
    with ZipFile(ROOT / "output/docx/agentshieldx-final-report.docx") as package:
        xml = ET.fromstring(package.read("word/document.xml"))
        found = []
        for p in xml.findall(".//w:p", NS):
            style = p.find("w:pPr/w:pStyle", NS)
            if style is not None and style.get(f"{{{NS['w']}}}val") == "Heading1":
                found.append("".join(p.itertext()))
        assert found == [f"{i} {title}" for i, title in headings]
        assert len([n for n in package.namelist() if n.startswith("word/media/")]) == 2
        assert b"oleObject" not in package.read("word/document.xml")
        assert not any(n.endswith("vbaProject.bin") for n in package.namelist())
    delivered = read(ART / "phase-21-deliverables.json")
    for name, expected in delivered["files"].items():
        assert digest((ROOT / name).read_bytes()) == expected, name
    book = (ROOT / "docs/phase-21-source-walkthrough.md").read_text(encoding="utf-8")
    snapshots = re.findall(
        r"^## (docs/report/[^\n]+)\n.*?^````python\n(.*?)^````", book, re.M | re.S
    )
    assert len(snapshots) == 4
    for name, source in snapshots:
        assert source.rstrip("\n") == (ROOT / name).read_text(encoding="utf-8").rstrip(
            "\n"
        ), name
    return {
        "status": "PASS",
        "sections": len(headings),
        "numbered_references": 15,
        "external_primary_sources": 9,
        "local_evidence_references": 6,
        "frozen_phase20_inputs_unchanged": len(frozen),
        "phase20_original_document_manifest_unchanged_sources": len(old_docs)
        - len(deltas),
        "phase20_expected_acceptance_delta": deltas,
        "accepted_baseline_files_unchanged": len(baseline["files"]),
        "selected_research_trials_reaggregated": claims["task_trials"],
        "api_operations": 59,
        "derived_charts_checked": 2,
        "delivered_files_checked": len(delivered["files"]),
        "complete_source_snapshots": len(snapshots),
        "new_trials": 0,
        "new_inference": 0,
        "scope": "Integrity and selected claim checks; visual review and prose "
        "review recorded separately",
        **research.markdown_checks(),
    }


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
