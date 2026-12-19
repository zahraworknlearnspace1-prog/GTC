from modules.lph_calculations import as_int, calculate_lph_values


def test_money_input_accepts_rupiah_and_grouped_separators():
    assert as_int("Rp 18.650.500") == 18_650_500
    assert as_int("18.650.500") == 18_650_500
    assert as_int("Rp43.815.325,00") == 43_815_325
    assert as_int("Rp43,815,325.00") == 43_815_325
    assert as_int("-Rp 1.250") == -1_250


def test_formula_calculation_accepts_formatted_editable_values():
    values = {
        7: "Rp 18.650.500",
        8: "Rp 293.733",
        9: "Rp 1.097.593",
        10: "Rp 284.999",
        11: "Rp 4.529.000",
        14: "Rp 18.959.500",
        19: "Rp 0",
        20: "Rp 0",
        22: "Rp 6.500",
        23: "Rp 1.000",
        25: "Rp 7.450.000",
    }
    calculated = calculate_lph_values(values)
    assert calculated[18] == 43_815_325
    assert calculated[24] == 43_822_825
    assert calculated[26] == 11_207_000
    assert calculated[27] == 1_000
