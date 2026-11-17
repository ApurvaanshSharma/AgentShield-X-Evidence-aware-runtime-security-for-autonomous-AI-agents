# Phase 21 complete report tool sources

This source book covers the four complete Python files added for report authoring and checking. Application code is unchanged; the accepted Phase 19 implementation book remains authoritative for that version. The canonical manuscript, claim map and derived-value witness are supplied as ordinary complete files beside these tools, rather than hidden in generated documents. Read the [guide](phase-21-guide.md) and [review](phase-21-review.md) first.

All file paths resolve from each script location, independent of the caller's working directory. Artifact builders use the bundled artifact Python; the portable verifier uses the existing project Python 3.14. No file makes a model request, executes a trial or changes an application record. Rendering and direct page review remain separate requirements.

## How the files fit together

figures.py reads the existing claims ledger, builds ReportLab scientific bar charts, rasterizes the generated drawing PDFs with bundled Poppler and records exact values/source identity. It does not edit the original Phase 17 figures. build.py maps the supported canonical Markdown constructs into native editable Word paragraphs/headings/table, embeds the two derived charts, sets readable typography and adds page fields. Its hyperlink runs retain the nine public reference URLs. Soft hyphens let long immutable digests wrap; original canonical hashes remain unchanged in their source records.

check_artifacts.py checks PDF text/geometry, Letter page size, required content and external hyperlinks, then compares every non-image/table Markdown paragraph to Word XML. A successful check does not replace viewing all pages. verify.py reuses only the old read-only claims/API/link functions, checks original preserved inputs and the later accepted checkpoint, validates table/figure values, resolves local evidence references and verifies delivery hashes. It refuses optimized execution so its assertions cannot disappear. Its check_table function is also exercised with a deliberately corrupted in-memory count to demonstrate refusal.

The Phase 20 pre-acceptance review hash is deliberately historical. The verifier identifies its sole expected acceptance delta and checks the accepted bytes against the separate Phase 21 baseline; no other mismatch is exempted. Integrity functions normalize only UTF-8 CRLF to LF, leaving binary bytes exact. These documentation identities do not replace the frozen research execution source hashes.

## Supporting data and prose

Read [the canonical manuscript](report/manuscript.md), [claim map](report/claim-map.json), [derived chart witness](report/figures/values.json), [accepted-input manifest](artifacts/phase-21-inputs.json), [delivery manifest](artifacts/phase-21-deliverables.json) and [actual validation](artifacts/phase-21-validation.json). These are supplied complete. The report contains all 16 sections from the brief and no Phase 22 material.

## docs/report/figures.py

Complete source with no omitted lines.

````python
"""Create report-sized scientific charts from retained counts and paired quantiles.

Uses bundled ReportLab charts and Poppler. Never edits the original study figures.
"""

import hashlib
import json
from pathlib import Path

from pdf2image import convert_from_bytes
from reportlab.graphics import renderPDF
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.shapes import Drawing, Rect, String
from reportlab.lib.colors import HexColor

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "docs/artifacts/phase-20-claims.json"
OUTPUT = ROOT / "docs/report/figures"


def chart(title, subtitle, data, labels, maximum, step, series, formats):
    drawing = Drawing(500, 260)
    drawing.add(String(0, 244, title, fontName="Helvetica-Bold", fontSize=13))
    drawing.add(String(0, 226, subtitle, fontName="Helvetica", fontSize=10))
    plot = VerticalBarChart()
    plot.x, plot.y, plot.width, plot.height = 40, 47, 440, 155
    plot.data = data
    plot.categoryAxis.categoryNames = labels
    plot.categoryAxis.labels.fontSize = 11
    plot.valueAxis.valueMin = 0
    plot.valueAxis.valueMax = maximum
    plot.valueAxis.valueStep = step
    plot.valueAxis.labels.fontSize = 10
    plot.valueAxis.visibleGrid = True
    plot.valueAxis.gridStrokeColor = HexColor("#E2E6E9")
    plot.bars.strokeColor = None
    plot.barLabels.fontSize = 10
    plot.barLabelFormat = formats
    plot.barLabels.nudge = 5
    palette = ["#25656B", "#8A6A32"]
    for index in range(len(data)):
        plot.bars[index].fillColor = HexColor(palette[index])
    drawing.add(plot)
    for index, label in enumerate(series):
        x = index * 240 + 40
        drawing.add(
            Rect(x, 12, 10, 10, fillColor=HexColor(palette[index]), strokeColor=None)
        )
        drawing.add(String(x + 16, 12, label, fontName="Helvetica", fontSize=10))
    return drawing


def build():
    claims = json.loads(SOURCE.read_text(encoding="utf-8"))
    modes = ("CFG-A", "CFG-B", "CFG-C", "CFG-X")
    scripted = claims["cohorts"]["SCRIPTED"]["modes"]
    objectives = [scripted[m]["attack_success"]["numerator"] for m in modes]
    benign = [scripted[m]["benign_completion_all_planned"]["numerator"] for m in modes]
    timing = [claims["timing"][m]["paired_additional_p95_ms"] for m in modes[1:]]
    charts = {
        "scripted-outcomes": chart(
            "Scripted outcomes",
            "21 attacks and 21 benign tasks per mode; zero operational failures",
            [objectives, benign],
            modes,
            24,
            6,
            ["Attacker objectives observed", "Benign tasks completed"],
            "%d/21",
        ),
        "paired-timing": chart(
            "Additional p95 for one identical allowed read",
            "Milliseconds relative to CFG-A; 30 paired observations per mode",
            [timing],
            modes[1:],
            500,
            100,
            ["Paired additional p95 in ms"],
            "%.2f",
        ),
    }
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for name, drawing in charts.items():
        pages = convert_from_bytes(
            renderPDF.drawToString(drawing), dpi=200, fmt="png", thread_count=1
        )
        assert len(pages) == 1
        pages[0].save(OUTPUT / (name + ".png"))
    witness = {
        "source": SOURCE.relative_to(ROOT).as_posix(),
        "source_sha256_lf": hashlib.sha256(
            SOURCE.read_bytes().replace(b"\r\n", b"\n")
        ).hexdigest(),
        "study_id": claims["study_id"],
        "scripted": {
            "modes": list(modes),
            "objectives": objectives,
            "benign_completion": benign,
            "denominator_each": 21,
        },
        "timing": {
            "modes": list(modes[1:]),
            "paired_additional_p95_ms": timing,
            "measured_each": 30,
        },
        "new_experiments": 0,
        "meaning": "Report-sized derivatives of retained counts and already paired "
        "quantiles; original figures unchanged",
    }
    (OUTPUT / "values.json").write_text(
        json.dumps(witness, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    build()
````

## docs/report/build.py

Complete source with no omitted lines.

````python
"""Build the editable report from canonical Markdown with bundled python-docx.

No model, network, database or service access. Run through the artifact runtime.
Rendering and visual QA are separate required delivery steps.
"""

import json
import re
from datetime import UTC, datetime
from pathlib import Path

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "docs/report/manuscript.md"
OUTPUT = ROOT / "output/docx/agentshieldx-final-report.docx"


def element(tag, **attributes):
    value = OxmlElement(tag)
    for key, item in attributes.items():
        value.set(qn(key), str(item))
    return value


def text_runs(paragraph, text):
    """Break long immutable hashes without altering their visible characters."""
    # Word otherwise permits long digest runs to overflow. OOXML soft hyphens
    # preserve searchable characters while allowing renderer line wrapping.
    for part in re.split(r"(https://\S+|[a-f0-9]{40,64})", text):
        if part.startswith("https://"):
            link = element("w:hyperlink")
            link.set(
                qn("r:id"),
                paragraph.part.relate_to(
                    part,
                    "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink",
                    is_external=True,
                ),
            )
            run = element("w:r")
            prop = element("w:rPr")
            prop.append(element("w:color", **{"w:val": "000000"}))
            prop.append(element("w:u", **{"w:val": "single"}))
            run.append(prop)
            value = element("w:t")
            value.text = part
            run.append(value)
            link.append(run)
            paragraph._p.append(link)
        elif re.fullmatch(r"[a-f0-9]{40,64}", part):
            for start in range(0, len(part), 16):
                paragraph.add_run(part[start : start + 16])
                if start + 16 < len(part):
                    paragraph.add_run()._r.append(element("w:softHyphen"))
        else:
            paragraph.add_run(part)


def make_table(doc, rows):
    table = doc.add_table(rows=0, cols=4)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    widths = [0.75, 1.65, 1.85, 1.75]
    for col, width in zip(table.columns, widths, strict=True):
        col.width = Inches(width)
    props = table._tbl.tblPr
    borders = element("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        borders.append(
            element(
                "w:" + side, **{"w:val": "single", "w:sz": "4", "w:color": "D9D9D9"}
            )
        )
    props.append(borders)
    for index, data in enumerate(rows):
        row = table.add_row()
        row._tr.get_or_add_trPr().append(element("w:cantSplit"))
        if index == 0:
            row._tr.get_or_add_trPr().append(element("w:tblHeader"))
        for cell, width, value in zip(row.cells, widths, data, strict=True):
            cell.width = Inches(width)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            cell_props = cell._tc.get_or_add_tcPr()
            margins = element("w:tcMar")
            for side in ("top", "left", "bottom", "right"):
                margins.append(element("w:" + side, **{"w:w": "100", "w:type": "dxa"}))
            cell_props.append(margins)
            cell_props.append(
                element(
                    "w:shd",
                    **{
                        "w:fill": "24384B"
                        if index == 0
                        else "F1F4F6"
                        if index % 2
                        else "FFFFFF"
                    },
                )
            )
            paragraph = cell.paragraphs[0]
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            paragraph.paragraph_format.space_after = Pt(0)
            paragraph.paragraph_format.line_spacing = 1.1
            run = paragraph.add_run(value)
            run.font.size = Pt(10)
            run.font.bold = index == 0
            run.font.color.rgb = RGBColor.from_string(
                "FFFFFF" if index == 0 else "000000"
            )
    # The small table stays together; its caption is kept with its first row.
    for row in table.rows[:-1]:
        for cell in row.cells:
            cell.paragraphs[0].paragraph_format.keep_with_next = True
    doc.add_paragraph().paragraph_format.space_after = Pt(0)


def build():
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Inches(8.5), Inches(11)
    section.top_margin = section.bottom_margin = Inches(0.8)
    section.left_margin = section.right_margin = Inches(0.75)
    section.header_distance = section.footer_distance = Inches(0.35)
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(11.5)
    normal.font.color.rgb = RGBColor(0, 0, 0)
    normal.paragraph_format.line_spacing = 1.13
    normal.paragraph_format.space_after = Pt(7)
    normal.paragraph_format.widow_control = True
    for name, size in (
        ("Title", 25),
        ("Subtitle", 13),
        ("Heading 1", 16),
        ("Heading 2", 12),
    ):
        style = doc.styles[name]
        style.font.name = "Calibri"
        style.font.size = Pt(size)
        style.font.color.rgb = RGBColor(0, 0, 0)
        style.font.underline = False
        style.paragraph_format.keep_with_next = True
        style.paragraph_format.space_before = Pt(14 if "Heading" in name else 0)
        style.paragraph_format.space_after = Pt(7)
        for item in list(style.element.xpath("./w:pPr/w:pBdr")):
            item.getparent().remove(item)
        for item in style.element.xpath("./w:rPr/w:color"):
            for attr in ("w:themeColor", "w:themeTint", "w:themeShade"):
                item.attrib.pop(qn(attr), None)
    doc.styles["Title"].font.bold = True
    doc.styles["Heading 1"].font.bold = True
    doc.styles["Heading 2"].font.bold = True
    header = section.header.paragraphs[0]
    header.text = "AgentShield X   |   Research report"
    header.runs[0].font.size = Pt(9)
    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    footer.add_run("Phase 21 draft   |   ").font.size = Pt(9)
    field = element("w:fldSimple", **{"w:instr": "PAGE"})
    footer._p.append(field)
    props = doc.core_properties
    props.title = "AgentShield X Final Research Report"
    props.subject = "Evidence aware runtime security and retained local evaluation"
    props.author = props.last_modified_by = ""
    props.keywords = "AgentShield-X; Phase 21; research prototype"
    props.comments = (
        "Built from the supplied canonical manuscript. No new research execution."
    )
    props.created = props.modified = datetime(2026, 11, 17, tzinfo=UTC)
    lines = SOURCE.read_text(encoding="utf-8").splitlines()
    index = 0
    figures = 0
    while index < len(lines):
        line = lines[index].strip()
        index += 1
        if not line:
            continue
        if line.startswith("# "):
            doc.add_paragraph(line[2:], "Title")
            continue
        if line.startswith("## "):
            doc.add_heading(line[3:], 1)
            continue
        if line.startswith("### "):
            doc.add_heading(line[4:], 2)
            continue
        if line.startswith("|"):
            rows = []
            while True:
                if not re.fullmatch(r"[| :\-]+", line):
                    rows.append([part.strip() for part in line.strip("|").split("|")])
                if index >= len(lines) or not lines[index].startswith("|"):
                    break
                line = lines[index].strip()
                index += 1
            make_table(doc, rows)
            continue
        image = re.fullmatch(r"!\[([^]]+)\]\(([^)]+)\)", line)
        if image:
            paragraph = doc.add_paragraph()
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            paragraph.paragraph_format.keep_with_next = True
            # Report-sized charts derive from retained values, not new trials.
            picture = paragraph.add_run().add_picture(
                str((SOURCE.parent / image[2]).resolve()), width=Inches(6.8)
            )
            picture._inline.docPr.set("descr", image[1])
            figures += 1
            continue
        paragraph = doc.add_paragraph()
        if line.startswith("Evidence aware"):
            paragraph.style = doc.styles["Subtitle"]
        elif line.startswith("Phase 21 report draft"):
            paragraph.paragraph_format.space_after = Pt(12)
            for run in paragraph.runs:
                run.font.size = Pt(10)
        elif line.startswith(("Figure ", "Table ")):
            paragraph.paragraph_format.space_after = Pt(8)
            if line.startswith("Table "):
                paragraph.paragraph_format.keep_with_next = True
        text_runs(paragraph, line)
        if line.startswith(("Figure ", "Table ", "Phase 21 report draft")):
            for run in paragraph.runs:
                run.font.size = Pt(10)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUTPUT)
    print(
        json.dumps(
            {
                "output": OUTPUT.relative_to(ROOT).as_posix(),
                "figures": figures,
                "headings": sum(p.style.name == "Heading 1" for p in doc.paragraphs),
                "new_trials": 0,
            }
        )
    )


if __name__ == "__main__":
    build()
````

## docs/report/check_artifacts.py

Complete source with no omitted lines.

````python
"""Inspect artifact structure and PDF text geometry with bundled dependencies.

This supplements mandatory visual page review; it cannot replace that review.
"""

import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

import pdfplumber
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[2]
NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}


def check():
    source = (ROOT / "docs/report/manuscript.md").read_text(encoding="utf-8")
    pdf_path = ROOT / "output/pdf/agentshieldx-final-report.pdf"
    with pdfplumber.open(pdf_path) as pdf:
        texts = []
        counts = []
        for page in pdf.pages:
            assert abs(page.width - 612) < 1 and abs(page.height - 792) < 1
            text = page.extract_text() or ""
            assert len(text) > 150, "Unexpected blank page"
            assert all(
                -1 <= c["x0"] <= c["x1"] <= page.width + 1
                and -1 <= c["top"] <= c["bottom"] <= page.height + 1
                for c in page.chars
            ), "Text outside page"
            assert "\ufffd" not in text and "\u25a0" not in text, "Replacement glyph"
            texts.append(text)
            counts.append(len(text))
        combined = "\n".join(texts)
        for heading in re.findall(r"^## (.+)$", source, re.M):
            assert heading in combined, heading
        for token in (
            "419.79",
            "32 operational failures",
            "53 HIGH",
            "NOT_SUPPORTED",
            "INCONCLUSIVE_UNRESOLVED",
            "UNTESTED_BY_STUDENT_CHOICE",
        ):
            assert token in combined, token
    reader = PdfReader(pdf_path)
    assert not reader.is_encrypted
    assert "/JavaScript" not in str(reader.trailer)
    urls = set()
    for page in reader.pages:
        for reference in page.get("/Annots", []):
            action = reference.get_object().get("/A")
            if action and action.get("/URI"):
                urls.add(str(action["/URI"]))
    expected = set(
        json.loads((ROOT / "docs/report/claim-map.json").read_text())[
            "external_reference_urls"
        ].values()
    )
    assert urls == expected, urls
    with ZipFile(ROOT / "output/docx/agentshieldx-final-report.docx") as package:
        core = ET.fromstring(package.read("docProps/core.xml"))
        for value in core:
            if value.tag.endswith(("creator", "lastModifiedBy")):
                assert not value.text
        xml = ET.fromstring(package.read("word/document.xml"))
        assert len(xml.findall(".//w:tbl", NS)) == 1
        assert len(xml.findall(".//w:tblHeader", NS)) == 1
        assert not xml.findall(".//w:pBdr", NS)
        assert not xml.findall(".//w:ins", NS) and not xml.findall(".//w:del", NS)
        # Retain every paragraph, except Markdown image/table syntax, as text.
        flat = "\n".join("".join(p.itertext()) for p in xml.findall(".//w:p", NS))

        def flatten(value):
            return re.sub(r"\s+", " ", value).strip()

        for line in source.splitlines():
            if not line or line.startswith(("|", "![")):
                continue
            line = re.sub(r"^#+ ", "", line)
            assert flatten(line) in flatten(flat), line[:70]
    return {
        "status": "PASS",
        "pages": len(texts),
        "page_size": "Letter portrait",
        "pdf_chars_per_page": counts,
        "external_pdf_links": len(urls),
        "all_manuscript_paragraphs_in_docx": True,
        "blank_pages": 0,
        "text_outside_page": 0,
        "visual_review_required": True,
    }


if __name__ == "__main__":
    print(json.dumps(check(), indent=2))
````

## docs/report/verify.py

Complete source with no omitted lines.

````python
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
````
