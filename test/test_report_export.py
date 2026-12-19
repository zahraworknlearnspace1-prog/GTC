from datetime import date
from io import BytesIO
from zipfile import ZipFile

from modules.report_export import build_lph_xlsx


def test_excel_export_contains_revised_formulas_compact_rows_and_all_accounts():
    report = {
        "date": date(2026, 12, 18),
        "outlet": "Outlet Uji",
        "values": {
            7: 1000, 8: 200, 9: 300, 10: 400, 11: 500, 12: 0,
            13: 0, 14: 800, 15: 0, 16: 0, 17: 0,
            18: 3200, 19: 100, 20: 50, 21: 9999, 22: 10, 23: 5,
            24: 3065, 25: 1234, 26: -374, 27: 5,
        },
        "accounts": {
            28: ("DISETORKAN KE REKENING (BRI)", "005101010101304"),
            29: ("DISETORKAN KE REKENING (BCA)", "3856151577"),
            30: ("(BRI KHUSUS PARKIR)", "3855758444"),
        },
        "account_name": "PESTA PORA ABADI",
    }
    content = build_lph_xlsx(report)
    assert content[:2] == b"PK"

    with ZipFile(BytesIO(content)) as archive:
        sheet_xml = archive.read("xl/worksheets/sheet1.xml").decode("utf-8")
        shared_strings = archive.read("xl/sharedStrings.xml").decode("utf-8")
        styles_xml = archive.read("xl/styles.xml").decode("utf-8")

    assert "SUM(B7:B17)" in sheet_xml
    assert "B18-B19-B20+B22+B23" in sheet_xml
    assert "B7-B19-B20+B22+B23-B25-B23" in sheet_xml
    assert "B23" in sheet_xml
    assert "005101010101304" in shared_strings
    assert "3856151577" in shared_strings
    assert "3855758444" in shared_strings
    assert "PARKIR" in shared_strings
    assert "NAMA REKENING" in shared_strings
    assert "Rp" in styles_xml


def test_excel_export_preserves_manual_overrides_on_calculated_rows():
    report = {
        "date": date(2026, 12, 18),
        "outlet": "Outlet Uji",
        "values": {
            7: 100, 8: 0, 9: 0, 10: 0, 11: 0, 12: 0, 13: 0, 14: 0,
            15: 0, 16: 0, 17: 0, 18: 123, 19: 0, 20: 0, 21: 0,
            22: 0, 23: 0, 24: 100, 25: 0, 26: 100, 27: 0,
        },
        "account_name": "PESTA PORA ABADI",
    }
    content = build_lph_xlsx(report)
    with ZipFile(BytesIO(content)) as archive:
        sheet_xml = archive.read("xl/worksheets/sheet1.xml").decode("utf-8")
    # TOTAL OMSET was manually changed to 123, so it is saved as an editable value.
    assert '<c r="B18"' in sheet_xml and '<f>SUM(B7:B17)</f>' not in sheet_xml
