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
