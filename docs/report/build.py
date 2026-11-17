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
