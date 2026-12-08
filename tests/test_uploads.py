"""Upload checks: a CA's GSTR-2B and purchase register, with plain errors for bad files."""

import io
import json
from decimal import Decimal
from pathlib import Path

import pytest

from gstagent import data, gstin
from gstagent.models import DocType
from gstagent.uploads import UploadError, read_gstr2b, read_purchase_register

GSTIN = data.SAMPLE.profile.gstin
TWO_B = data.SAMPLE.gstr2b_file().read_bytes()
REGISTER = (Path(__file__).parent / "fixtures" / "uploads" / "purchase_register.csv").read_bytes()
HEAD = ",".join(data.BOOK_COLUMNS)


def bad(fn, *args) -> str:
    with pytest.raises(UploadError) as e:
        fn(*args)
    return str(e.value)


def test_a_real_gstr2b_is_accepted():
    assert read_gstr2b(TWO_B, GSTIN, "102026")["data"]["gstin"] == GSTIN


def test_gstr2b_problems_are_explained():
    assert "isn't a JSON file" in bad(read_gstr2b, b"%PDF-1.4", GSTIN, "102026")
    assert "isn't a GSTR-2B" in bad(read_gstr2b, b'{"hello": 1}', GSTIN, "102026")
    assert "not this client's" in bad(read_gstr2b, TWO_B, "27AAAAA0000A1Z5", "102026")
    assert "is for 10-2026, not 11-2026" in bad(read_gstr2b, TWO_B, GSTIN, "112026")
    doc = json.loads(TWO_B)
    doc["data"]["docdata"] = {"b2b": []}
    assert "no invoices" in bad(read_gstr2b, json.dumps(doc).encode(), GSTIN, "102026")
    doc = json.loads(TWO_B)
    del doc["data"]["docdata"]["b2b"][0]["inv"][0]["dt"]
    assert "Download it again" in bad(read_gstr2b, json.dumps(doc).encode(), GSTIN, "102026")


def test_gstr2b_with_amounts_in_per_rate_items_is_accepted():
    doc = json.loads(TWO_B)
    inv = doc["data"]["docdata"]["b2b"][0]["inv"][0]
    half = {k: str(Decimal(inv.pop(k)) / 2) for k in ("txval", "igst", "cgst", "sgst")}
    inv["items"] = [{"rt": 18, **half}, {"rt": 18, **half}]  # the portal's own download shape
    got = read_gstr2b(json.dumps(doc).encode(), GSTIN, "102026")
    rec = next(r for r in data.portal_records_from_2b(got) if r.inum == inv["inum"])
    assert rec.txval == 2 * Decimal(half["txval"])


@pytest.mark.parametrize("change", [
    lambda b2b: b2b[0]["inv"][0].update(val="twelve hundred"),  # not an amount
    lambda b2b: b2b[0]["inv"][0].update(dt="31-02-2026"),       # not a real date
    lambda b2b: b2b[0]["inv"].insert(0, "SGT/1"),               # an invoice that isn't a record
    lambda b2b: b2b.insert(0, "Sri Ganesh Traders"),            # a supplier that isn't a record
])
def test_a_broken_invoice_gets_a_plain_message(change):
    doc = json.loads(TWO_B)
    change(doc["data"]["docdata"]["b2b"])
    msg = bad(read_gstr2b, json.dumps(doc).encode(), GSTIN, "102026")
    assert msg == "An invoice in this GSTR-2B is missing or has a wrong field. Download it again."


def test_the_sample_register_reads_back_as_the_same_books(tmp_path):
    text, n = read_purchase_register(REGISTER)
    assert n == len(data.SAMPLE.books())
    (tmp_path / "books.csv").write_text(text)
    got, want = data.load_books(tmp_path), data.SAMPLE.books()
    assert [(b.invoice_no, b.doc_type, b.invoice_date, b.taxable_value, b.cgst) for b in got] == \
           [(b.invoice_no, b.doc_type, b.invoice_date, b.taxable_value, b.cgst) for b in want]


def test_register_accepts_common_spreadsheet_habits():
    raw = (HEAD.upper() + "\n"                       # header in capitals
           "29RDLPS1950Q1Z5,Sri Ganesh Traders,SGT/1,2026-10-14,\"1,20,000.00\",18,0,\"10,800\",\"10,800\"\n"
           ",,,,,,,,\n"                                # a blank line
           "29RDLPS1950Q1Z5,Sri Ganesh Traders,SGT/2,14/10/2026,100,18,0,9,9\n").encode()
    text, n = read_purchase_register(raw)
    assert n == 2 and "14-10-2026,120000.00" in text


def test_register_problems_name_the_row():
    assert "missing these columns: rate" in bad(read_purchase_register, HEAD.replace(",rate", "").encode() + b"\n")
    msg = bad(read_purchase_register, (HEAD + "\n"
              "29RDLPS1950Q1Z5,A,,14-10-2026,100,18,0,9,9\n"
              "29RDLPS1950Q1Z5,A,X/2,31-02-2026,100,18,0,9,9\n"
              "29RDLPS1950Q1Z5,A,X/3,14-10-2026,abc,18,0,9,9\n"
              "29RDLPS1950Q1Z5,A,X/4,14-10-2026,-5,18,0,9,9\n").encode())
    assert "Row 2: the invoice number is empty" in msg
    assert "Row 3: the date '31-02-2026' is not a real date" in msg
    assert "Row 4: taxable value 'abc' is not a number" in msg
    assert "Row 5: taxable value is negative" in msg
    assert "doc type 'XYZ' is not INV, CRN or DBN" in bad(read_purchase_register, (HEAD + ",doc_type\n"
              "29RDLPS1950Q1Z5,A,X/5,14-10-2026,100,18,0,9,9,XYZ\n").encode())
    assert "no bills" in bad(read_purchase_register, (HEAD + "\n").encode())
    assert "CSV" in bad(read_purchase_register, b"\xff\xfe\x00bad")


def test_the_purchase_register_template_reads_as_an_invoice_and_a_credit_note(tmp_path):
    raw = (Path(__file__).parent.parent / "docs" / "purchase-register-template.csv").read_bytes()
    assert raw.decode().splitlines()[0] == ",".join((*data.BOOK_COLUMNS, "doc_type", "supplier_filing"))
    text, n = read_purchase_register(raw)
    assert n == 2
    (tmp_path / "books.csv").write_text(text)
    bills = data.load_books(tmp_path)
    assert [b.doc_type for b in bills] == [DocType.INVOICE, DocType.CREDIT_NOTE]
    for b in bills:
        assert gstin.check(b.supplier_gstin_raw).valid
        assert b.igst == 0 and b.cgst == b.sgst == b.taxable_value * b.rate / 200


def test_a_bill_listed_once_per_rate_is_one_bill():
    from gstagent.uploads import read_purchase_register
    head = "supplier_gstin,supplier_name,invoice_no,invoice_date,taxable_value,rate,igst,cgst,sgst\n"
    rows = ("29BTGPB9133V1ZT,Bharath Electricals,BE/1,05-10-2026,1000,18,0,90,90\n"
            "29BTGPB9133V1ZT,Bharath Electricals,be/1,05-10-2026,500,5,0,12.50,12.50\n")
    text, n = read_purchase_register((head + rows).encode())
    assert n == 1 and ",1500," in text and ",102.50,102.50," in text
    two_dates = rows.replace("be/1,05-10-2026", "be/1,06-10-2026")
    with pytest.raises(UploadError, match="two dates"):
        read_purchase_register((head + two_dates).encode())


def test_a_register_with_tally_style_column_names_is_read():
    head = "GSTIN/UIN,Party Name,Supplier Invoice No.,Invoice Date,Taxable Value,Rate,Integrated Tax,Central Tax,State Tax\n"
    text, n = read_purchase_register((head + "29BTGPB9133V1ZT,Bharath Electricals,BE/1,05-10-2026,1000,18,0,90,90\n").encode())
    assert n == 1 and text.startswith("supplier_gstin,supplier_name,invoice_no") and "BE/1" in text


def _xlsx(rows: list[list]) -> bytes:
    """A minimal Excel file: text as shared strings, numbers as numbers (as Excel saves them)."""
    import zipfile
    strings, sheet = [], []
    for r, row in enumerate(rows, 1):
        cells = []
        for c, v in enumerate(row):
            ref = f"{chr(65 + c)}{r}"
            if isinstance(v, str):
                strings.append(v)
                cells.append(f'<c r="{ref}" t="s"><v>{len(strings) - 1}</v></c>')
            else:
                cells.append(f'<c r="{ref}"><v>{v}</v></c>')
        sheet.append(f'<row r="{r}">{"".join(cells)}</row>')
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("xl/sharedStrings.xml", f'<sst {ns}>' + "".join(f"<si><t>{s}</t></si>" for s in strings) + "</sst>")
        z.writestr("xl/worksheets/sheet1.xml", f'<worksheet {ns}><sheetData>{"".join(sheet)}</sheetData></worksheet>')
    return buf.getvalue()


def test_an_excel_register_with_tally_names_and_excel_dates_is_read():
    raw = _xlsx([["GSTIN/UIN", "Party Name", "Supplier Invoice No.", "Invoice Date", "Taxable Value", "Rate",
                  "Integrated Tax", "Central Tax", "State Tax"],
                 ["29BTGPB9133V1ZT", "Bharath Electricals", "BE/1", 46300, 1000, 18, 0, 89.99999999999, 90]])
    text, n = read_purchase_register(raw)
    assert n == 1 and "BE/1" in text and ",90.00," in text
    assert data_date(text) == "05-10-2026"   # Excel day 46300 is 5 Oct 2026
    with pytest.raises(UploadError, match="Excel"):
        read_purchase_register(b"PK\x03\x04 not really a zip")


def data_date(text: str) -> str:
    return text.splitlines()[1].split(",")[3]
