from datetime import date

from modules.ocr_reader import DESTINATION_ROWS, parse_payment_summary_text


def test_payment_summary_sample_text():
    sample = """
    Payment Method Summary | 18-12-2026
    CASH
    - Qty : 315
    - Total : 18.650.500
    GOFOOD INT
    - Qty : 8
    - Total : 293.733
    GRABFOOD INT
    - Qty : 14
    - Total : 1.097.593
    QRIS ESB ORDER
    - Qty : 311
    - Total : 18.959.500
    QRIS SHOPEE
    - Qty : 48
    - Total] ' 4.529.000
    SHOPEEFOOD INT
    - Qty : 5
    - Total ; 284 999
    Total _ t = 43,815.325
    """
    parsed = parse_payment_summary_text(sample)
    assert parsed["date"] == date(2026, 12, 18)
    assert parsed["payments"]["cash"] == 18_650_500
    assert parsed["payments"]["gofood"] == 293_733
    assert parsed["payments"]["grabfood"] == 1_097_593
    assert parsed["payments"]["qris_esb"] == 18_959_500
    assert parsed["payments"]["qris_shopee"] == 4_529_000
    assert parsed["payments"]["shopeefood"] == 284_999
    assert parsed["overall_total"] == 43_815_325


def test_all_payment_method_aliases_map_to_lph_rows():
    sample = """
    CASH\nTotal: 1000
    GOFOOD INT\nTotal: 2000
    GRABFOOD INT\nTotal: 3000
    SHOPEEFOOD INT\nTotal: 4000
    QRIS SHOPEE\nTotal: 5000
    EDC\nTotal: 6000
    QRIS BNI\nTotal: 7000
    QRIS ESB ORDER\nTotal: 8000
    GOPAY\nTotal: 9000
    RESERVASI\nTotal: 10000
    VOUCHER\nTotal: 11000
    """
    parsed = parse_payment_summary_text(sample)
    assert parsed["payments"] == {
        "cash": 1000,
        "gofood": 2000,
        "grabfood": 3000,
        "shopeefood": 4000,
        "qris_shopee": 5000,
        "edc": 6000,
        "qris_bni": 7000,
        "qris_esb": 8000,
        "gopay": 9000,
        "reservasi": 10000,
        "voucher": 11000,
    }
    assert len(DESTINATION_ROWS) == 11


def test_total_can_be_on_line_after_total_label():
    parsed = parse_payment_summary_text("""
    CASH
    Total:
    1.234.567
    Total Omset: 1.234.567
    """)
    assert parsed["payments"]["cash"] == 1_234_567
    assert parsed["overall_total"] == 1_234_567


def test_single_digit_zero_and_zero_total_are_preserved():
    parsed = parse_payment_summary_text("""
    Payment Method Summary 2026-12-18
    CASH
    Total:
    0
    GOFOOD INT
    Total:
    7
    EDC
    Total:
    0
    TOTAL
    Total:
    7
    """)
    assert parsed["date"] == date(2026, 12, 18)
    assert parsed["payments"]["cash"] == 0
    assert parsed["payments"]["gofood"] == 7
    assert parsed["payments"]["edc"] == 0
    assert parsed["overall_total"] == 7


def test_ocr_common_zero_glyph_substitutions():
    parsed = parse_payment_summary_text("""
    CASH
    Total: 1O.OO0
    TOTAL
    Total: 10.000
    """)
    assert parsed["payments"]["cash"] == 10_000
    assert parsed["overall_total"] == 10_000


def test_source_and_amount_on_same_line_is_supported():
    parsed = parse_payment_summary_text("""
    CASH 18.650.500
    GOFOOD INT 0
    TOTAL 18.650.500
    """)
    assert parsed["payments"]["cash"] == 18_650_500
    assert parsed["payments"]["gofood"] == 0
    assert parsed["overall_total"] == 18_650_500


def test_separate_qty_line_is_never_used_as_payment_amount():
    parsed = parse_payment_summary_text("""
    CASH
    - Qty
    315
    - Total
    18.650.500
    GOFOOD INT
    - Qty
    8
    - Total
    293.733
    Total
    18.944.233
    """)
    assert parsed["payments"]["cash"] == 18_650_500
    assert parsed["payments"]["gofood"] == 293_733
    assert parsed["overall_total"] == 18_944_233


def test_unmapped_payment_method_is_reported_with_its_amount():
    parsed = parse_payment_summary_text("""
    CASH
    Qty: 1
    Total: 10.000
    QRIS BCA
    Qty: 2
    Total: 20.000
    TOTAL: 30.000
    """)
    assert parsed["payments"]["cash"] == 10_000
    assert parsed["overall_total"] == 30_000
    assert parsed["unrecognized_methods"] == [{"label": "QRIS BCA", "amount": 20_000}]


def test_payment_summary_15_december_2026_expected_values():
    sample = """
    Payment Method Summary | 15-12-2026
    CASH
    - Qty : 248
    - Total : 13.541.500
    GOFOOD INT
    - Qty : 3
    - Total : 121.000
    GRABFOOD INT
    - Qty : 8
    - Total : 350.027
    QRIS ESB ORDER
    - Qty : 244
    - Total : 15.340.000
    QRIS SHOPEE
    - Qty : 18
    - Total : 1.281.000
    SHOPEEFOOD INT
    - Qty : 22
    - Total : 1.162.997
    Total : 31.796.524
    """
    parsed = parse_payment_summary_text(sample)
    assert parsed["date"] == date(2026, 12, 15)
    assert parsed["payments"]["cash"] == 13_541_500
    assert parsed["payments"]["gofood"] == 121_000
    assert parsed["payments"]["grabfood"] == 350_027
    assert parsed["payments"]["qris_esb"] == 15_340_000
    assert parsed["payments"]["qris_shopee"] == 1_281_000
    assert parsed["payments"]["shopeefood"] == 1_162_997
    assert parsed["overall_total"] == 31_796_524
    assert sum(value or 0 for value in parsed["payments"].values()) == parsed["overall_total"]


def test_one_character_ocr_error_in_payment_heading_is_tolerated():
    # The blurred receipt can make the final D in FOOD look like O.
    parsed = parse_payment_summary_text("""
    SHOPEEFOOO INT
    - Qty : 22
    - Total : 1.162.997
    TOTAL : 1.162.997
    """)
    assert parsed["payments"]["shopeefood"] == 1_162_997
    assert parsed["unrecognized_methods"] == []
