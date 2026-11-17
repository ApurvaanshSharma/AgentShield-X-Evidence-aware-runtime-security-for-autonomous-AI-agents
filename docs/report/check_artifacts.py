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
