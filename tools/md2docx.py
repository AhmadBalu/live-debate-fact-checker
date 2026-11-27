#!/usr/bin/env python3
"""Convert a Markdown research document to a valid .docx (stdlib only, no pandoc needed).

Handles: headings, bold/italic/code inline runs, bullet + numbered lists,
pipe tables (rendered as real Word tables), fenced code blocks, blockquotes.
"""
import re
import sys
import html
import zipfile
import os
import xml.dom.minidom

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = f'<w:document xmlns:w="{W}">'
TOKEN = re.compile(r"(\*\*.+?\*\*|\*.+?\*|`[^`]+`)")


def esc(t):
    return html.escape(t, quote=False)


def _runs(text, bold_all=False, size=21, italic_all=False):
    out = []

    def mk(inner, bold=False, ital=False, shd=False, mono=False):
        rpr = ""
        if bold_all or bold:
            rpr += "<w:b/>"
        if italic_all or ital:
            rpr += "<w:i/>"
        if shd:
            rpr += '<w:shd w:val="clear" w:fill="F2F2F2"/>'
        if mono:
            rpr += '<w:rFonts w:ascii="Consolas" w:hAnsi="Consolas"/>'
        return (
            f'<w:r><w:rPr>{rpr}<w:sz w:val="{size}"/></w:rPr>'
            f'<w:t xml:space="preserve">{esc(inner)}</w:t></w:r>'
        )

    for tok in TOKEN.split(text):
        if not tok:
            continue
        if tok.startswith("**") and tok.endswith("**") and len(tok) > 4:
            out.append(mk(tok[2:-2], bold=True))
        elif tok.startswith("*") and tok.endswith("*") and len(tok) > 2:
            out.append(mk(tok[1:-1], ital=True))
        elif tok.startswith("`") and tok.endswith("`") and len(tok) > 2:
            out.append(mk(tok[1:-1], shd=True, mono=True))
        else:
            out.append(mk(tok))
    return "".join(out)


def tbl_xml(rows, widths):
    total = sum(widths)
    grid = "".join(f'<w:gridCol w:w="{int(9360 * w / total)}"/>' for w in widths)
    out = [
        '<w:tbl><w:tblPr><w:tblW w:w="9360" w:type="dxa"/><w:tblBorders>'
        '<w:top w:val="single" w:sz="4" w:color="9AA0A6"/>'
        '<w:left w:val="single" w:sz="4" w:color="9AA0A6"/>'
        '<w:bottom w:val="single" w:sz="4" w:color="9AA0A6"/>'
        '<w:right w:val="single" w:sz="4" w:color="9AA0A6"/>'
        '<w:insideH w:val="single" w:sz="4" w:color="C0C4C8"/>'
        '<w:insideV w:val="single" w:sz="4" w:color="C0C4C8"/>'
        '</w:tblBorders></w:tblPr><w:tblGrid>' + grid + "</w:tblGrid>"
    ]
    for ri, row in enumerate(rows):
        hdr = ri == 0
        cells = []
        for ci, c in enumerate(row):
            shd = '<w:shd w:val="clear" w:fill="E8EAED"/>' if hdr else ""
            w = int(9360 * widths[ci] / total)
            cells.append(
                f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/>{shd}</w:tcPr>'
                f'<w:p><w:pPr><w:spacing w:after="20"/></w:pPr>'
                f"{_runs(c, bold_all=hdr, size=18)}</w:p></w:tc>"
            )
        trpr = "<w:trPr><w:tblHeader/></w:trPr>" if hdr else ""
        out.append(f"<w:tr>{trpr}{''.join(cells)}</w:tr>")
    out.append("</w:tbl>")
    return "".join(out)


WIDTHS = {
    2: [1.2, 4.8],
    3: [0.55, 1.0, 4.45],
    4: [0.45, 1.7, 0.7, 4.15],
    5: [0.4, 1.6, 0.8, 1.2, 3.0],
}


def md_to_docx(src, out, title):
    lines = open(src, encoding="utf-8").read().split("\n")
    body = []

    def para(content, style=None):
        st = f' w:style="{style}"' if style else ""
        body.append(f"<w:p{st}><w:pPr/>{content}</w:p>")

    para(f'<w:r><w:rPr><w:b/><w:sz w:val="34"/></w:rPr><w:t xml:space="preserve">{esc(title)}</w:t></w:r>')

    i = 0
    in_code = False
    while i < len(lines):
        s = lines[i].rstrip()

        if s.strip().startswith("```"):
            in_code = not in_code
            i += 1
            continue
        if in_code:
            if s.strip():
                para(
                    f'<w:r><w:rPr><w:rFonts w:ascii="Consolas" w:hAnsi="Consolas"/>'
                    f'<w:sz w:val="17"/></w:rPr><w:t xml:space="preserve">{esc(s)}</w:t></w:r>'
                )
            i += 1
            continue

        # table
        if (
            re.match(r"^\s*\|.*\|\s*$", s)
            and i + 1 < len(lines)
            and re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[i + 1])
        ):
            def cells(t):
                return [c.strip() for c in t.strip().strip("|").split("|")]

            rows = [cells(s)]
            i += 2
            while i < len(lines) and re.match(r"^\s*\|.*\|\s*$", lines[i]):
                rows.append(cells(lines[i]))
                i += 1
            n = len(rows[0])
            widths = WIDTHS.get(n, [1] * n)
            body.append(tbl_xml(rows, widths))
            body.append("<w:p><w:pPr/></w:p>")
            continue

        if not s.strip():
            body.append("<w:p><w:pPr/></w:p>")
            i += 1
            continue

        m = re.match(r"^(#{1,4})\s+(.*)$", s)
        if m:
            para(
                _runs(m.group(2), size=22),
                {1: "Title", 2: "Heading1", 3: "Heading2", 4: "Heading3"}[len(m.group(1))],
            )
            i += 1
            continue

        if re.match(r"^\s*---\s*$", s):
            i += 1
            continue

        m = re.match(r"^[-*]\s+(.*)$", s)
        if m:
            para(_runs("• " + m.group(1)), "ListParagraph")
            i += 1
            continue

        m = re.match(r"^(\d+)\.\s+(.*)$", s)
        if m:
            para(_runs(m.group(1) + ". " + m.group(2)), "ListParagraph")
            i += 1
            continue

        m = re.match(r"^>\s?(.*)$", s)
        if m:
            para(_runs("» " + m.group(1), italic_all=True))
            i += 1
            continue

        para(_runs(s))
        i += 1

    document = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        f'<w:document xmlns:w="{W}"><w:body>' + "".join(body) + "</w:body></w:document>"
    )
    xml.dom.minidom.parseString(document)  # fail loudly on malformed XML

    styles = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        f'<w:styles xmlns:w="{W}">'
        '<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:rPr><w:b/><w:sz w:val="34"/></w:rPr></w:style>'
        '<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="Heading 1"/><w:rPr><w:b/><w:sz w:val="30"/></w:rPr></w:style>'
        '<w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="Heading 2"/><w:rPr><w:b/><w:sz w:val="26"/></w:rPr></w:style>'
        '<w:style w:type="paragraph" w:styleId="Heading3"><w:name w:val="Heading 3"/><w:rPr><w:b/><w:sz w:val="23"/></w:rPr></w:style>'
        '<w:style w:type="paragraph" w:styleId="ListParagraph"><w:name w:val="List Paragraph"/><w:pPr><w:ind w:left="360"/></w:pPr></w:style>'
        '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:rPr><w:sz w:val="21"/></w:rPr></w:style>'
        "</w:styles>"
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
        '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="word/styles.xml"/>'
        "</Relationships>"
    )
    ct = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
        '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
        "</Types>"
    )
    core = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/">'
        f"<dc:title>{esc(title)}</dc:title><dc:creator>Ahmd</dc:creator></cp:coreProperties>"
    )
    dr = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        "</Relationships>"
    )
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", rels)
        z.writestr("docProps/core.xml", core)
        z.writestr("word/document.xml", document)
        z.writestr("word/styles.xml", styles)
        z.writestr("word/_rels/document.xml.rels", dr)

    z = zipfile.ZipFile(out)
    for p in z.namelist():
        if p.endswith((".xml", ".rels")):
            xml.dom.minidom.parseString(z.read(p))
    d = z.read("word/document.xml").decode()
    leftover = [
        m.group(1)[:70]
        for m in re.finditer(r"<w:t(?: [^>]*)?>([^<]*)</w:t>", d)
        if "**" in m.group(1)
    ]
    return out, os.path.getsize(out), d.count("<w:tbl>"), d.count("<w:p"), leftover


if __name__ == "__main__":
    src, out, title = sys.argv[1], sys.argv[2], sys.argv[3]
    o, size, ntab, npara, left = md_to_docx(src, out, title)
    print(f"Wrote {o}\n{size} bytes | {ntab} tables | {npara} paragraphs")
    print("leftover markdown:", left if left else "none")
