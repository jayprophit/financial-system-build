"""Generate small binary-format fixtures (DOCX, XLSX, PDF) using only the
standard library, so the demo and tests exercise real parsers without any
third-party dependencies. Run: python3 examples/make_fixtures.py"""

import os
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))


def make_docx(path):
    doc = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
        '<w:p><w:r><w:t>Release checklist</w:t></w:r></w:p>'
        '<w:p><w:r><w:t># Retention specification</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>The archive system must retain deleted notes for thirty days in encrypted storage.</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>The archive system should provide a restore endpoint for owners.</w:t></w:r></w:p>'
        '</w:body></w:document>'
    )
    ct = ('<?xml version="1.0" encoding="UTF-8"?>'
          '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="xml" ContentType="application/xml"/>'
          '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
          '</Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
            '</Relationships>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", rels)
        z.writestr("word/document.xml", doc)


def make_xlsx(path):
    ss = ('<?xml version="1.0" encoding="UTF-8"?>'
          '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
          '<si><t>requirement_id</t></si><si><t>component</t></si><si><t>status</t></si>'
          '<si><t>INF-0001</t></si><si><t>sync-engine</t></si><si><t>MAPPED</t></si>'
          '<si><t>INF-0003</t></si><si><t>offline-store</t></si><si><t>REGISTERED</t></si>'
          '</sst>')
    sheet = ('<?xml version="1.0" encoding="UTF-8"?>'
             '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
             '<row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c><c r="C1" t="s"><v>2</v></c></row>'
             '<row r="2"><c r="A2" t="s"><v>3</v></c><c r="B2" t="s"><v>4</v></c><c r="C2" t="s"><v>5</v></c></row>'
             '<row r="3"><c r="A3" t="s"><v>6</v></c><c r="B3" t="s"><v>7</v></c><c r="C3" t="s"><v>8</v></c></row>'
             '</sheetData></worksheet>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("xl/sharedStrings.xml", ss)
        z.writestr("xl/worksheets/sheet1.xml", sheet)


def make_pdf(path):
    """Minimal uncompressed one-page PDF with two text-showing operators."""
    text_ops = b"BT /F1 12 Tf 72 720 Td (The backup service must verify every restore before reporting success.) Tj ET\nBT /F1 12 Tf 72 700 Td (The backup service must encrypt backups at rest.) Tj ET"
    objs = []
    objs.append(b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n")
    objs.append(b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n")
    objs.append(b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n")
    objs.append(b"4 0 obj << /Length " + str(len(text_ops)).encode() + b" >> stream\n" + text_ops + b"\nendstream endobj\n")
    objs.append(b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n")
    out = b"%PDF-1.4\n"
    offsets = []
    for o in objs:
        offsets.append(len(out))
        out += o
    xref_pos = len(out)
    out += b"xref\n0 " + str(len(objs) + 1).encode() + b"\n0000000000 65535 f \n"
    for off in offsets:
        out += ("%010d 00000 n \n" % off).encode()
    out += b"trailer << /Size " + str(len(objs) + 1).encode() + b" /Root 1 0 R >>\nstartxref\n" + str(xref_pos).encode() + b"\n%%EOF\n"
    with open(path, "wb") as fh:
        fh.write(out)


def main():
    src = os.path.join(HERE, "sources")
    os.makedirs(src, exist_ok=True)
    make_docx(os.path.join(src, "retention-spec.docx"))
    make_xlsx(os.path.join(src, "requirement-map.xlsx"))
    make_pdf(os.path.join(src, "backup-requirements.pdf"))
    with open(os.path.join(src, "device-diagram.png"), "wb") as fh:
        fh.write(b"\x89PNG\r\n\x1a\n" + b"\x00" * 32)
    print("fixtures written to", src)


if __name__ == "__main__":
    sys.exit(main())
