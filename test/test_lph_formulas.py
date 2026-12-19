from modules.lph_calculations import calculate_lph_values


def test_revised_lph_formula_rules():
    values = {
        7: 18_650_500,
        8: 293_733,
        9: 1_097_593,
        10: 284_999,
        11: 4_529_000,
        12: 0,
        13: 0,
        14: 18_959_500,
        15: 0,
        16: 0,
        17: 0,
        19: 100_000,
        20: 50_000,
        21: 999_999,  # Must not enter either formula.
        22: 10_000,
        23: 5_000,
        25: 1_000_000,
    }
    calculated = calculate_lph_values(values)

    expected_total = sum(values[row] for row in range(7, 18))
    assert calculated[18] == expected_total
    assert calculated[24] == expected_total - 100_000 - 50_000 + 10_000 + 5_000
    assert calculated[26] == 18_650_500 - 100_000 - 50_000 + 10_000 + 5_000 - 1_000_000 - 5_000
    assert calculated[27] == 5_000


def test_parkir_is_added_then_deducted_from_sisa_setor_as_requested():
    values = {7: 1_000, 19: 0, 20: 0, 22: 0, 23: 100, 25: 300}
    calculated = calculate_lph_values(values)
    assert calculated[26] == 700
    assert calculated[27] == 100


def test_lph_15_december_reference_report_values():
    values = {
        7: 13_541_500,
        8: 121_000,
        9: 350_027,
        10: 1_162_997,
        11: 1_281_000,
        12: 0,
        13: 0,
        14: 15_340_000,
        15: 0,
        16: 0,
        17: 0,
        19: 0,
        20: 0,
        21: 0,
        22: 500,
        23: 0,
        25: 3_850_000,
    }
    calculated = calculate_lph_values(values)
    assert calculated[18] == 31_796_524
    assert calculated[24] == 31_797_024
    assert calculated[26] == 9_692_000
    assert calculated[27] == 0
