// Builds a report addendum Word file from its Markdown:
//   docs/report/addendum.md   -> output/docx/agentshieldx-report-addendum-a.docx
//   docs/report/addendum-b.md -> output/docx/agentshieldx-report-addendum-b.docx
// Needs Node.js and the `docx` npm package (not a project dependency): run
//   npm install docx   in a scratch folder, then
//   node build-addendum.js <addendum.md> <out.docx>
// The PDF was rendered with the same private LibreOffice as the Phase 21 report:
//   soffice --headless --convert-to pdf <out.docx>

// Build the report addendum Word file from the canonical Markdown.
const fs = require("fs");
const {
  Document, Packer, Paragraph, TextRun, HeadingLevel, Table, TableRow, TableCell,
  WidthType, ShadingType, AlignmentType, Footer, PageNumber, LevelFormat, BorderStyle,
} = require("docx");

const [, , source, output] = process.argv;
const lines = fs.readFileSync(source, "utf8").split("\n");
const FONT = "Calibri";
const BODY = 22; // 11 pt
const TABLE_WIDTH = 9360; // 6.5 in at 1 in margins

// Inline markup: **bold**, `code`, [text](link) -> text.
const LINK = /\[([^\]]+)\]\(([^)]+)\)/g;
const fileName = (target, label) => target.split("#")[0].split("/").pop() || label;

function runs(text, base = {}, inTable = false) {
  // In tables print the linked file name; elsewhere keep the link text.
  text = text.replace(LINK, (_, label, target) => (inTable ? fileName(target, label) : label));
  const out = [];
  const pattern = /(\*\*[^*]+\*\*|`[^`]+`)/g;
  let last = 0;
  let m;
  while ((m = pattern.exec(text))) {
    if (m.index > last) out.push(new TextRun({ text: text.slice(last, m.index), ...base }));
    const token = m[0];
    if (token.startsWith("**")) out.push(new TextRun({ text: token.slice(2, -2), bold: true, ...base }));
    else out.push(new TextRun({ text: token.slice(1, -1), font: "Consolas", size: 20, ...base }));
    last = m.index + token.length;
  }
  if (last < text.length) out.push(new TextRun({ text: text.slice(last), ...base }));
  return out;
}

const border = { style: BorderStyle.SINGLE, size: 4, color: "999999" };
const borders = { top: border, bottom: border, left: border, right: border };

function table(rows) {
  const cells = rows.map((r) => r.replace(/^\||\|$/g, "").split("|").map((c) => c.trim()));
  const header = cells[0];
  const body = cells.slice(2); // skip the --- separator row
  const n = header.length;
  // Weight columns by their longest text, with a floor, summing to the table width.
  const lengths = header.map((_, i) => Math.max(...cells.filter((_, k) => k !== 1).map((r) => (r[i] || "").length), 6));
  const total = lengths.reduce((a, b) => a + b, 0);
  // Never narrower than the column's longest single word, so words do not split.
  const longestWord = header.map((_, i) =>
    Math.max(...cells.filter((_, k) => k !== 1).map((r) =>
      Math.max(...(r[i] || "").replace(LINK, (_, l, x) => fileName(x, l)).split(/\s+/).map((w) => w.length)))));
  // Short columns (dates, IDs) fit their whole cell on one line.
  const need = lengths.map((l, i) => (l <= 12 ? l : longestWord[i]));
  const widths = lengths.map((l, i) =>
    Math.max(need[i] * 115 + 260, Math.round((TABLE_WIDTH * l) / total)));
  const scale = TABLE_WIDTH / widths.reduce((a, b) => a + b, 0);
  const finalWidths = widths.map((w) => Math.floor(w * scale));
  finalWidths[n - 1] += TABLE_WIDTH - finalWidths.reduce((a, b) => a + b, 0);
  const row = (values, isHeader) =>
    new TableRow({
      tableHeader: isHeader,
      cantSplit: true,
      children: values.map((v, i) =>
        new TableCell({
          borders,
          width: { size: finalWidths[i], type: WidthType.DXA },
          shading: isHeader ? { fill: "E8EEF4", type: ShadingType.CLEAR, color: "auto" } : undefined,
          margins: { top: 60, bottom: 60, left: 100, right: 100 },
          children: [new Paragraph({ spacing: { after: 0 }, children: runs(v, { size: 19, ...(isHeader ? { bold: true } : {}) }, true) })],
        }),
      ),
    });
  return new Table({
    width: { size: TABLE_WIDTH, type: WidthType.DXA },
    columnWidths: finalWidths,
    rows: [row(header, true), ...body.map((r) => row(r, false))],
  });
}

const children = [];
let i = 0;
let first = true;
while (i < lines.length) {
  const line = lines[i];
  if (!line.trim()) { i++; continue; }
  if (line.startsWith("# ")) {
    children.push(new Paragraph({ heading: HeadingLevel.TITLE, children: runs(line.slice(2)) }));
    i++; continue;
  }
  if (line.startsWith("## ")) {
    children.push(new Paragraph({ heading: HeadingLevel.HEADING_1, children: runs(line.slice(3)) }));
    i++; continue;
  }
  if (line.startsWith("|")) {
    const rows = [];
    while (i < lines.length && lines[i].startsWith("|")) rows.push(lines[i++]);
    children.push(table(rows));
    children.push(new Paragraph({ children: [] }));
    continue;
  }
  if (line.startsWith("- ")) {
    while (i < lines.length && lines[i].startsWith("- ")) {
      children.push(new Paragraph({ numbering: { reference: "bullets", level: 0 }, children: runs(lines[i].slice(2)) }));
      i++;
    }
    continue;
  }
  // Paragraph: join consecutive non-blank, non-structural lines.
  const parts = [];
  while (i < lines.length && lines[i].trim() && !/^(#|\||- )/.test(lines[i])) parts.push(lines[i++].trim());
  const text = parts.join(" ");
  children.push(new Paragraph({
    children: runs(text, first ? { italics: true, size: 24 } : {}),
    ...(first ? { alignment: AlignmentType.LEFT } : {}),
  }));
  first = false;
}

const doc = new Document({
  creator: "",
  title: lines.find((l) => l.startsWith("# ")).slice(2).trim(),
  styles: {
    default: { document: { run: { font: FONT, size: BODY }, paragraph: { spacing: { after: 140, line: 264 } } } },
    paragraphStyles: [
      { id: "Title", name: "Title", basedOn: "Normal", next: "Normal",
        run: { font: FONT, size: 36, bold: true },
        paragraph: { spacing: { before: 0, after: 160 }, keepNext: true } },
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal",
        run: { font: FONT, size: 28, bold: true, color: "1F3A5F" },
        paragraph: { spacing: { before: 280, after: 120 }, keepNext: true, outlineLevel: 0 } },
    ],
  },
  numbering: {
    config: [{ reference: "bullets", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•",
      alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 540, hanging: 270 } } } }] }],
  },
  sections: [{
    properties: { page: { size: { width: 12240, height: 15840 }, margin: { top: 1440, bottom: 1440, left: 1440, right: 1440 } } },
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER,
      children: [new TextRun({ children: ["Page ", PageNumber.CURRENT, " of ", PageNumber.TOTAL_PAGES], size: 18 })] })] }) },
    children,
  }],
});

Packer.toBuffer(doc).then((buffer) => {
  fs.writeFileSync(output, buffer);
  console.log("wrote", output, buffer.length, "bytes,", children.length, "blocks");
});
