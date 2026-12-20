"""Export a content folder's content.md to a Word document (.docx) for clients who edit in Word or Google Docs.

Usage: python infra/scripts/export_docx.py <content dir> --client <slug> [--out file.docx]
Writes clients/<slug>/output/deliverables/<YYYY-MM-DD>_<topic>.docx by default (same naming as render_content.mjs --pdf).
Keeps headings, paragraphs, bold/italic, links, bullet and numbered lists, the answer box, tables and images with captions.
Front matter becomes a small metadata table at the top (title, meta description, URL, target keyword, author, dates).
"""
import argparse, datetime, json, pathlib, re, sys

try:
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Inches, Pt, RGBColor
except ImportError:
    sys.exit("python-docx is not installed: pip install python-docx")

ROOT = pathlib.Path(__file__).resolve().parents[2]
INLINE = re.compile(r"(\*\*[^*]+\*\*|\*[^*\s][^*]*\*|`[^`]+`|\[[^\]]+\]\([^)]+\))")


def front_matter(text):
    if not text.startswith("---"):
        return {}, text
    _, fm, body = text.split("---", 2)
    meta = {}
    for line in fm.splitlines():
        m = re.match(r"^([A-Za-z_]+):\s*(.*)$", line)
        if m:
            meta[m.group(1)] = m.group(2).strip().strip('"')
    return meta, body


def hex_color(h, default="222222"):
    h = (h or default).lstrip("#")
    return RGBColor.from_string(h.upper() if len(h) == 6 else default)


def add_link(par, text, url, color):
    rel = par.part.relate_to(url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True)
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), rel)
    run = OxmlElement("w:r")
    props = OxmlElement("w:rPr")
    c = OxmlElement("w:color"); c.set(qn("w:val"), str(color)); props.append(c)
    u = OxmlElement("w:u"); u.set(qn("w:val"), "single"); props.append(u)
    run.append(props)
    t = OxmlElement("w:t"); t.text = text; t.set(qn("xml:space"), "preserve"); run.append(t)
    link.append(run)
    par._p.append(link)


def inline(par, text, link_color, base_url):
    for part in INLINE.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            par.add_run(part[2:-2]).bold = True
        elif part.startswith("`") and part.endswith("`"):
            r = par.add_run(part[1:-1]); r.font.name = "Consolas"
        elif part.startswith("[") and "](" in part:
            label, url = re.match(r"\[([^\]]+)\]\(([^)]+)\)", part).groups()
            if url.startswith("/"):
                url = base_url.rstrip("/") + url
            add_link(par, label, url, link_color)
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            par.add_run(part[1:-1]).italic = True
        else:
            par.add_run(part)


def shade(cell, hex_fill):
    tcPr = cell._tc.get_or_add_tcPr()
    s = OxmlElement("w:shd"); s.set(qn("w:val"), "clear"); s.set(qn("w:color"), "auto"); s.set(qn("w:fill"), hex_fill)
    tcPr.append(s)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir"); ap.add_argument("--client", required=True); ap.add_argument("--out", default="")
    a = ap.parse_args()
    d = pathlib.Path(a.dir).resolve()
    cdir = ROOT / "clients" / a.client
    meta, body = front_matter((d / "content.md").read_text(encoding="utf-8"))
    design = json.loads((cdir / "knowledge" / "design-guideline.json").read_text(encoding="utf-8")) if (cdir / "knowledge" / "design-guideline.json").exists() else {}
    cfg = json.loads((cdir / "knowledge" / "config.json").read_text(encoding="utf-8"))
    colors = design.get("colors", {})
    primary = (colors.get("primary") or "#333333").lstrip("#")
    ink = colors.get("ink") or "#222222"
    font = (design.get("fonts", {}) or {}).get("body") or "Calibri"
    base_url = (cfg.get("client", {}) or {}).get("website", "")

    doc = Document()
    st = doc.styles["Normal"]; st.font.name = font; st.font.size = Pt(11); st.font.color.rgb = hex_color(ink)
    for lvl in (1, 2, 3):
        hs = doc.styles[f"Heading {lvl}"]; hs.font.name = font; hs.font.color.rgb = hex_color(ink if lvl > 1 else primary)
    for s in doc.sections:
        s.left_margin = s.right_margin = Inches(1)

    # metadata block
    rows = [(k, meta.get(k, "")) for k in ("title", "meta_description", "url", "target_keyword", "author", "published", "last_updated") if meta.get(k)]
    if rows:
        t = doc.add_table(rows=0, cols=2); t.style = "Table Grid"
        for k, v in rows:
            r = t.add_row().cells
            r[0].text = k.replace("_", " ").capitalize(); r[1].text = v
            shade(r[0], "F2F2F2"); r[0].paragraphs[0].runs[0].bold = True
        doc.add_paragraph()

    lines = body.strip("\n").splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        if not line.strip() or line.strip().startswith("<!--"):
            i += 1; continue
        m = re.match(r"^(#{1,4})\s+(.*)$", line)
        if m:
            doc.add_heading(re.sub(r"\*\*", "", m.group(2)), level=min(len(m.group(1)), 3)); i += 1; continue
        if line.startswith("!["):
            mm = re.match(r"!\[([^\]]*)\]\(([^)]+)\)", line)
            img = (d / mm.group(2)) if mm else None
            if img and img.exists():
                doc.add_picture(str(img), width=Inches(6.0))
                doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
            i += 1; continue
        if line.startswith("|"):
            block = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                block.append(lines[i].strip()); i += 1
            cells = [[c.strip() for c in r.strip("|").split("|")] for r in block if not re.match(r"^\|[\s:|-]+\|$", r)]
            ncol = max(len(r) for r in cells)
            t = doc.add_table(rows=0, cols=ncol); t.style = "Table Grid"
            for ri, r in enumerate(cells):
                row = t.add_row().cells
                for ci in range(ncol):
                    p = row[ci].paragraphs[0]
                    inline(p, r[ci] if ci < len(r) else "", primary, base_url)
                    if ri == 0:
                        shade(row[ci], "F2F2F2")
                        for run in p.runs: run.bold = True
            doc.add_paragraph(); continue
        if line.startswith(">"):
            p = doc.add_paragraph(); p.paragraph_format.left_indent = Inches(0.3)
            inline(p, line.lstrip("> ").strip(), primary, base_url)
            for run in p.runs: run.font.size = Pt(12)
            i += 1; continue
        if re.match(r"^\s*[-*]\s+", line):
            inline(doc.add_paragraph(style="List Bullet"), re.sub(r"^\s*[-*]\s+", "", line), primary, base_url); i += 1; continue
        if re.match(r"^\s*\d+\.\s+", line):
            inline(doc.add_paragraph(style="List Number"), re.sub(r"^\s*\d+\.\s+", "", line), primary, base_url); i += 1; continue
        para = [line.strip()]
        i += 1
        while i < len(lines) and lines[i].strip() and not re.match(r"^(#|!\[|\||>|\s*[-*]\s|\s*\d+\.\s)", lines[i]):
            para.append(lines[i].strip()); i += 1
        inline(doc.add_paragraph(), " ".join(para), primary, base_url)

    out = pathlib.Path(a.out) if a.out else cdir / "output" / "deliverables" / f"{datetime.date.today():%Y-%m-%d}_{d.name[11:] or 'content'}.docx"
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(out)
    print(f"docx: {out}")


if __name__ == "__main__":
    main()
