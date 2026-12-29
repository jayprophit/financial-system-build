"""Generate small binary-format finance fixtures (DOCX, XLSX, PDF, PNG) using
only the Python standard library so parsers are exercised without third-party
dependencies. Run: python3 scripts/make_fixtures.py"""

import os
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), "sources")


def make_docx(path):
    doc = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
        '<w:p><w:r><w:t>Accounting control policy</w:t></w:r></w:p>'
        '<w:p><w:r><w:t># Reconciliation controls</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>The finance operator must reconcile the internal ledger against the broker statement every business day.</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>The system should flag any account whose balance differs from the broker statement by more than one penny.</w:t></w:r></w:p>'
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
    strings = ["symbol", "asset_class", "engine", "BTC", "crypto", "Trading",
               "SPY", "etf", "Portfolio", "GB00B24XFJ94", "bond", "Yield", "GBP", "cash", "Capital"]
    ss = ('<?xml version="1.0" encoding="UTF-8"?>'
          '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
          + "".join(f"<si><t>{s}</t></si>" for s in strings) + '</sst>')
    rows = [[0, 1, 2], [3, 4, 5], [6, 7, 8], [9, 10, 11], [12, 13, 14]]
    sheet_rows = ""
    for r_i, row in enumerate(rows, 1):
        cells = "".join(
            f'<c r="{chr(65 + c_i)}{r_i}" t="s"><v>{idx}</v></c>' for c_i, idx in enumerate(row)
        )
        sheet_rows += f'<row r="{r_i}">{cells}</row>'
    sheet = ('<?xml version="1.0" encoding="UTF-8"?>'
             '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
             f'<sheetData>{sheet_rows}</sheetData></worksheet>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("xl/sharedStrings.xml", ss)
        z.writestr("xl/worksheets/sheet1.xml", sheet)


def make_pdf(path):
    text_ops = (b"BT /F1 12 Tf 72 720 Td (The settlement service must settle every paper trade on a T+0 basis.) Tj ET\n"
                b"BT /F1 12 Tf 72 700 Td (The settlement service must record fees separately from principal.) Tj ET")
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
    os.makedirs(SRC, exist_ok=True)
    make_docx(os.path.join(SRC, "accounting-control-policy.docx"))
    make_xlsx(os.path.join(SRC, "instrument-map.xlsx"))
    make_pdf(os.path.join(SRC, "settlement-controls.pdf"))
    with open(os.path.join(SRC, "core-ledger-diagram.png"), "wb") as fh:
        fh.write(b"\x89PNG\r\n\x1a\n" + b"\x00" * 32)
    print("finance fixtures written to", SRC)


if __name__ == "__main__":
    sys.exit(main())
