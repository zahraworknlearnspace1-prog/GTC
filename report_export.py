"""Build a compact, editable two-column LPH AR Excel report."""
from __future__ import annotations

from datetime import date, datetime
from io import BytesIO
from typing import Any

import xlsxwriter


REPORT_LABELS = {
    7: "Omset Cash",
    8: "Omset Go Resto",
    9: "Omset Grab",
    10: "Omset Shopeepay",
    11: "Omset Qris Shopee",
    12: "Omset EDC",
    13: "Omset Qris BNI",
    14: "Omset Qris ESB",
    15: "Omset Gopay",
    16: "Omset Reservasi",
    17: "Omset Voucher",
    18: "TOTAL OMSET",
    19: "Complimen",
    20: "Salah Input Nota",
    21: "Reservasi",
    22: "Pendapatan Lain Lain",
    23: "Pendapatan Parkir",
    24: "NILAI FAKTUR PENJUALAN GIS",
    25: "SETOR OMSET 1",
    26: "SISA SETOR",
    27: "PARKIR",
}

DEFAULT_ACCOUNTS = {
    28: ("DISETORKAN KE REKENING (BRI)", "005101010101304"),
    29: ("DISETORKAN KE REKENING (BCA)", "3856151577"),
    30: ("(BRI KHUSUS PARKIR)", "3855758444"),
}


def build_lph_xlsx(report: dict[str, Any]) -> bytes:
    output = BytesIO()
    workbook = xlsxwriter.Workbook(output, {"in_memory": True})
    sheet = workbook.add_worksheet("LPH AR")
    sheet.hide_gridlines(2)
    sheet.set_column("A:A", 43)
    sheet.set_column("B:B", 28)
    sheet.set_default_row(20)

    # Very light formatting only: compact and easy to read on mobile.
    ink = "#343238"
    border = "#DCD7D1"
    ivory = "#F8F5F1"
    blue = "#EAF1F7"
    pale_teal = "#EDF4F1"
    pale_maroon = "#F3E9ED"
    pale_green = "#EEF4EC"
    soft_yellow = "#FFF3D6"

    base = {"font_color": ink, "border": 1, "border_color": border, "valign": "vcenter"}
    title_fmt = workbook.add_format({**base, "bold": True, "font_size": 14, "align": "center", "bg_color": ivory})
    outlet_fmt = workbook.add_format({**base, "bold": True, "align": "center", "bg_color": ivory})
    header_fmt = workbook.add_format({**base, "bold": True, "bg_color": blue})
    date_fmt = workbook.add_format({**base, "bold": True, "align": "right", "bg_color": blue, "num_format": "dd-mm-yyyy"})
    currency_format = '\"Rp\"#,##0.00;[Red]-\"Rp\"#,##0.00;\"Rp\"0.00'
    label_fmt = workbook.add_format({**base, "bg_color": soft_yellow})
    input_fmt = workbook.add_format({**base, "align": "right", "num_format": currency_format, "bg_color": soft_yellow})
    strong_label_fmt = workbook.add_format({**base, "bold": True, "bg_color": pale_teal})
    strong_value_fmt = workbook.add_format({**base, "bold": True, "align": "right", "num_format": currency_format, "bg_color": pale_teal})
    balance_label_fmt = workbook.add_format({**base, "bold": True, "font_color": "#762E40", "bg_color": pale_maroon})
    balance_value_fmt = workbook.add_format({**base, "bold": True, "font_color": "#762E40", "align": "right", "num_format": currency_format, "bg_color": pale_maroon})
    account_label_fmt = workbook.add_format({**base, "bold": True, "bg_color": pale_green})
    account_value_fmt = workbook.add_format({**base, "bold": True, "align": "right", "bg_color": pale_green, "num_format": "@"})
    name_value_fmt = workbook.add_format({**base, "bold": True, "align": "right", "bg_color": ivory})

    sheet.merge_range("A3:B3", "LAPORAN PENJUALAN HARIAN", title_fmt)
    sheet.set_row(2, 27)
    sheet.merge_range("A4:B4", (report.get("outlet") or "").strip(), outlet_fmt)
    sheet.set_row(3, 23)

    sheet.write("A6", "TANGGAL", header_fmt)
    report_date = report.get("date")
    if isinstance(report_date, date):
        sheet.write_datetime("B6", datetime.combine(report_date, datetime.min.time()), date_fmt)
    else:
        sheet.write_blank("B6", None, date_fmt)

    values = report.get("values", {})
    expected_total = sum(int(values.get(row, 0) or 0) for row in range(7, 18))
    expected_faktur = expected_total - int(values.get(19, 0) or 0) - int(values.get(20, 0) or 0) + int(values.get(22, 0) or 0) + int(values.get(23, 0) or 0)
    expected_sisa = int(values.get(7, 0) or 0) - int(values.get(19, 0) or 0) - int(values.get(20, 0) or 0) + int(values.get(22, 0) or 0) + int(values.get(23, 0) or 0) - int(values.get(25, 0) or 0) - int(values.get(23, 0) or 0)
    expected_parkir = int(values.get(23, 0) or 0)

    for row_num, label in REPORT_LABELS.items():
        if row_num in (18, 24):
            sheet.write(f"A{row_num}", label, strong_label_fmt)
            expected = expected_total if row_num == 18 else expected_faktur
            formula = "=SUM(B7:B17)" if row_num == 18 else "=B18-B19-B20+B22+B23"
            current = int(values.get(row_num, 0) or 0)
            if current == expected:
                sheet.write_formula(f"B{row_num}", formula, strong_value_fmt, current)
            else:
                # Preserve a manual override made in the web form.
                sheet.write_number(f"B{row_num}", current, strong_value_fmt)
        elif row_num == 26:
            sheet.write(f"A{row_num}", label, balance_label_fmt)
            current = int(values.get(row_num, 0) or 0)
            if current == expected_sisa:
                sheet.write_formula("B26", "=B7-B19-B20+B22+B23-B25-B23", balance_value_fmt, current)
            else:
                sheet.write_number("B26", current, balance_value_fmt)
        elif row_num == 27:
            sheet.write(f"A{row_num}", label, strong_label_fmt)
            current = int(values.get(row_num, 0) or 0)
            if current == expected_parkir:
                sheet.write_formula("B27", "=B23", strong_value_fmt, current)
            else:
                sheet.write_number("B27", current, strong_value_fmt)
        else:
            sheet.write(f"A{row_num}", label, label_fmt)
            sheet.write_number(f"B{row_num}", int(values.get(row_num, 0)), input_fmt)

    accounts = report.get("accounts", {})
    for row_num, default_pair in DEFAULT_ACCOUNTS.items():
        label, number = accounts.get(row_num, default_pair)
        sheet.write(f"A{row_num}", str(label), account_label_fmt)
        sheet.write_string(f"B{row_num}", str(number), account_value_fmt)

    sheet.write("A31", "NAMA REKENING", account_label_fmt)
    sheet.write("B31", str(report.get("account_name") or "PESTA PORA ABADI"), name_value_fmt)

    # No blank separator rows: a single continuous report from title to bank details.
    sheet.freeze_panes(6, 0)
    sheet.set_landscape()
    sheet.fit_to_pages(1, 1)
    sheet.set_margins(0.25, 0.25, 0.35, 0.35)
    sheet.print_area("A3:B31")
    workbook.close()
    return output.getvalue()
