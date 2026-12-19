"""LPH AR reader with an editable, copy-friendly two-column report table."""
from __future__ import annotations

import hashlib
import re
from datetime import date, datetime
from typing import Any

import pandas as pd
import streamlit as st

from modules.ocr_reader import DESTINATION_ROWS, OCRUnavailableError, read_payment_summary
from modules.lph_calculations import as_int as _as_int, calculate_lph_values
from modules.report_export import build_lph_xlsx


MANUAL_ROWS = {
    19: "Complimen",
    20: "Salah Input Nota",
    21: "Reservasi",
    22: "Pendapatan Lain Lain",
    23: "Pendapatan Parkir",
}

ACCOUNT_DEFAULTS = {
    28: ("DISETORKAN KE REKENING (BRI)", "005101010101304"),
    29: ("DISETORKAN KE REKENING (BCA)", "3856151577"),
    30: ("(BRI KHUSUS PARKIR)", "3855758444"),
    31: ("NAMA REKENING", "PESTA PORA ABADI"),
}

PAYMENT_LABELS = {row: label for row, (label, _source) in DESTINATION_ROWS.items()}
DERIVED_ROWS = (18, 24, 26, 27)
SOURCE_ROWS = tuple(range(7, 18)) + tuple(range(19, 24)) + (25,)
ALL_MONEY_ROWS = list(range(7, 18)) + list(MANUAL_ROWS) + [18, 24, 25, 26, 27]

TABLE_FIELDS: list[tuple[str, Any]] = [("outlet", None), ("date", None)]
TABLE_FIELDS.extend(("money", row) for row in range(7, 28))
TABLE_FIELDS.extend(("account", row) for row in (28, 29, 30, 31))


def _format_rupiah(value: int) -> str:
    return f"Rp {int(value):,}".replace(",", ".")


def _model_key(file_hash: str) -> str:
    return f"lph_model_{file_hash}"


def _editor_key(file_hash: str) -> str:
    return f"lph_editor_{file_hash}"


def _parse_report_date(value: Any) -> date | None:
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    text = str(value or "").strip()
    for fmt in ("%d-%m-%Y", "%d/%m/%Y", "%Y-%m-%d", "%Y/%m/%d"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def _initialise_model(file_hash: str, parsed: dict[str, Any], *, reset: bool = False) -> None:
    key = _model_key(file_hash)
    if key in st.session_state and not reset:
        return

    payments = parsed.get("payments", {})
    values: dict[int, int] = {}
    for row, (_label, source_key) in DESTINATION_ROWS.items():
        found = payments.get(source_key) if source_key else None
        values[row] = 0 if found is None else _as_int(found)
    for row in MANUAL_ROWS:
        values[row] = 0
    values[25] = 0
    values.update(calculate_lph_values(values))

    st.session_state[key] = {
        "outlet": "",
        # Never silently substitute today's date when the receipt date was not read.
        "date_text": parsed.get("date").strftime("%d-%m-%Y") if parsed.get("date") else "",
        "values": values,
        "accounts": {row: pair[1] for row, pair in ACCOUNT_DEFAULTS.items()},
        "overrides": set(),
    }
    st.session_state.pop(_editor_key(file_hash), None)


def _table_rows(model: dict[str, Any]) -> pd.DataFrame:
    records: list[dict[str, str]] = [
        {"URAIAN": "NAMA OUTLET", "NILAI": str(model.get("outlet", ""))},
        {"URAIAN": "TANGGAL", "NILAI": str(model.get("date_text", ""))},
    ]
    values = model["values"]
    for row in range(7, 18):
        records.append({"URAIAN": PAYMENT_LABELS[row], "NILAI": _format_rupiah(values.get(row, 0))})
    records.extend([
        {"URAIAN": "TOTAL OMSET", "NILAI": _format_rupiah(values.get(18, 0))},
        {"URAIAN": MANUAL_ROWS[19], "NILAI": _format_rupiah(values.get(19, 0))},
        {"URAIAN": MANUAL_ROWS[20], "NILAI": _format_rupiah(values.get(20, 0))},
        {"URAIAN": MANUAL_ROWS[21], "NILAI": _format_rupiah(values.get(21, 0))},
        {"URAIAN": MANUAL_ROWS[22], "NILAI": _format_rupiah(values.get(22, 0))},
        {"URAIAN": MANUAL_ROWS[23], "NILAI": _format_rupiah(values.get(23, 0))},
        {"URAIAN": "NILAI FAKTUR PENJUALAN GIS", "NILAI": _format_rupiah(values.get(24, 0))},
        {"URAIAN": "SETOR OMSET 1", "NILAI": _format_rupiah(values.get(25, 0))},
        {"URAIAN": "SISA SETOR", "NILAI": _format_rupiah(values.get(26, 0))},
        {"URAIAN": "PARKIR", "NILAI": _format_rupiah(values.get(27, 0))},
    ])
    for row in (28, 29, 30, 31):
        label, _default = ACCOUNT_DEFAULTS[row]
        records.append({"URAIAN": label, "NILAI": str(model["accounts"].get(row, _default))})
    return pd.DataFrame(records, columns=["URAIAN", "NILAI"])


def _recalculate_model(model: dict[str, Any]) -> None:
    calculated = calculate_lph_values(model["values"])
    for row, value in calculated.items():
        model["values"][row] = value


def _on_table_change(file_hash: str) -> None:
    """Copy edited table cells into app state, then refresh derived values."""
    key = _model_key(file_hash)
    editor_key = _editor_key(file_hash)
    model = st.session_state.get(key)
    widget_state = st.session_state.get(editor_key, {})
    if not model or not isinstance(widget_state, dict):
        return

    edited_rows = widget_state.get("edited_rows", {})
    source_was_edited = False
    overrides = set(model.get("overrides", set()))

    for row_index, changes in edited_rows.items():
        try:
            index = int(row_index)
        except (TypeError, ValueError):
            continue
        if not isinstance(changes, dict) or "NILAI" not in changes:
            continue
        if not 0 <= index < len(TABLE_FIELDS):
            continue
        field_type, field_value = TABLE_FIELDS[index]
        new_value = str(changes.get("NILAI", "") or "").strip()
        if field_type == "outlet":
            model["outlet"] = new_value
        elif field_type == "date":
            model["date_text"] = new_value
        elif field_type == "account":
            model["accounts"][field_value] = new_value
        elif field_type == "money":
            model["values"][field_value] = _as_int(new_value)
            if field_value in DERIVED_ROWS:
                overrides.add(field_value)
            elif field_value in SOURCE_ROWS:
                source_was_edited = True

    if source_was_edited:
        # Agreed project behaviour: any source edit refreshes all calculated rows.
        overrides.clear()
        _recalculate_model(model)
    else:
        # Preserve a manual override until a source input is edited again.
        model["overrides"] = overrides

    st.session_state[key] = model
    # The edits are now persisted in the app model; clear the delta so the next
    # data_editor render starts from these values instead of replaying old cells.
    st.session_state.pop(editor_key, None)


def _build_export_report(model: dict[str, Any]) -> dict[str, Any]:
    account_map = {
        row: (ACCOUNT_DEFAULTS[row][0], str(model["accounts"].get(row, ACCOUNT_DEFAULTS[row][1])))
        for row in (28, 29, 30)
    }
    account_map[31] = ("NAMA REKENING", str(model["accounts"].get(31, "PESTA PORA ABADI")))
    return {
        "date": _parse_report_date(model.get("date_text")),
        "outlet": str(model.get("outlet", "")).strip(),
        "values": dict(model["values"]),
        "accounts": account_map,
        "account_name": str(model["accounts"].get(31, "PESTA PORA ABADI")),
    }


def _render_report_table(file_hash: str, model: dict[str, Any]) -> None:
    st.markdown('<div class="gtc-lph-title">LAPORAN PENJUALAN HARIAN</div>', unsafe_allow_html=True)
    st.caption("Klik sel pada kolom NILAI untuk mengedit. Tabel dapat disalin atau ditempel langsung ke spreadsheet.")
    st.data_editor(
        _table_rows(model),
        key=_editor_key(file_hash),
        on_change=_on_table_change,
        args=(file_hash,),
        hide_index=True,
        disabled=["URAIAN"],
        num_rows="fixed",
        height=850,
        row_height=31,
        use_container_width=True,
        column_config={
            "URAIAN": st.column_config.TextColumn("URAIAN", width="large", help="Nama kolom laporan"),
            "NILAI": st.column_config.TextColumn("NILAI", width="medium", help="Nominal, tanggal, atau informasi rekening"),
        },
    )


def render_lph_ar() -> None:
    st.markdown("## LPH AR")
    st.caption("Unggah foto Payment Method Summary. Nominal dibaca dari baris Total, bukan Qty.")

    uploaded = st.file_uploader(
        "Upload foto Payment Method Summary",
        type=["jpg", "jpeg", "png", "webp"],
        accept_multiple_files=False,
        key="lph_ar_upload",
        help="Foto akan diluruskan dan bayangannya dikoreksi sebelum OCR. Pastikan angka di kertas tetap terlihat.",
    )
    if uploaded is None:
        st.info("Unggah satu foto Payment Method Summary untuk memulai.")
        return

    image_bytes = uploaded.getvalue()
    file_hash = hashlib.sha1(image_bytes).hexdigest()[:12]
    result_key = f"lph_ocr_result_{file_hash}"
    st.caption(f"File dipilih: {uploaded.name} · {len(image_bytes) / 1024:.0f} KB")

    if st.button("Baca Foto", type="primary", use_container_width=True, key=f"read_lph_{file_hash}"):
        with st.spinner("Meluruskan foto, mengoreksi bayangan, membaca tanggal dan nominal Total..."):
            try:
                parsed_result = read_payment_summary(image_bytes)
                st.session_state[result_key] = parsed_result
                _initialise_model(file_hash, parsed_result, reset=True)
                st.session_state[f"lph_ocr_error_{file_hash}"] = None
            except OCRUnavailableError as exc:
                st.session_state[f"lph_ocr_error_{file_hash}"] = str(exc)
            except Exception as exc:
                st.session_state[f"lph_ocr_error_{file_hash}"] = f"Pembacaan gagal: {exc}"

    error = st.session_state.get(f"lph_ocr_error_{file_hash}")
    if error:
        st.error(error)
        return

    parsed: dict[str, Any] | None = st.session_state.get(result_key)
    if parsed is None:
        st.info("Tekan **Baca Foto** untuk memulai pembacaan. Hasil tetap harus diperiksa sebelum closing.")
        return

    _initialise_model(file_hash, parsed)
    model = st.session_state[_model_key(file_hash)]
    payments = parsed.get("payments", {})
    detected_count = sum(value is not None for value in payments.values())
    receipt_total = parsed.get("overall_total")
    parsed_sum = sum(_as_int(value) for value in payments.values() if value is not None)
    unrecognized = parsed.get("unrecognized_methods", [])

    if detected_count == 0:
        st.error("Belum ada nominal metode pembayaran yang dikenali. Jangan gunakan hasil ini untuk closing sebelum foto diperiksa.")
    elif receipt_total is None:
        missing_count = len(payments) - detected_count
        st.warning(
            f"{detected_count} metode terbaca, tetapi TOTAL pada struk belum berhasil dibaca. "
            f"{missing_count} metode yang tidak ditemukan diisi Rp 0. Periksa setiap nominal."
        )
    elif parsed_sum != _as_int(receipt_total):
        st.warning(
            f"Jumlah nominal yang dikenali ({_format_rupiah(parsed_sum)}) berbeda dari TOTAL struk "
            f"({_format_rupiah(_as_int(receipt_total))}). Jangan gunakan hasil sebelum diperiksa."
        )
    elif unrecognized:
        st.warning("Total metode yang dikenali belum memasukkan metode tidak dikenal. Periksa struk sebelum closing.")
    elif _as_int(parsed.get("consensus_count", 0)) < detected_count:
        st.warning(
            f"Total cocok, tetapi hanya {parsed.get('consensus_count', 0)} dari {detected_count} "
            "nominal yang konsisten pada beberapa percobaan OCR. Periksa angka yang belum konsisten."
        )
    else:
        st.success(
            f"Pembacaan terverifikasi: {detected_count} metode terbaca, jumlahnya cocok dengan TOTAL struk "
            f"({_format_rupiah(_as_int(receipt_total))}), dan {parsed.get('consensus_count', 0)} metode "
            "mendapat dukungan pembacaan berulang."
        )

    if parsed.get("date") is None:
        st.warning("Tanggal pada struk belum terbaca. Kolom TANGGAL sengaja dikosongkan agar tidak terisi tanggal tebakan.")
    elif parsed.get("date_support", 0) < 2:
        st.warning("Tanggal dibaca dari satu percobaan OCR saja. Pastikan tanggal di tabel sesuai dengan struk.")

    if unrecognized:
        details = "; ".join(
            f"{item.get('label', 'Metode tidak dikenal')}: {_format_rupiah(_as_int(item.get('amount')))}"
            for item in unrecognized
        )
        st.warning(f"Metode pembayaran yang belum ada mapping: {details}. Jangan abaikan nominal ini.")

    _render_report_table(file_hash, model)

    export_report = _build_export_report(model)
    if export_report["date"] is None:
        st.warning("Format tanggal belum valid. Gunakan format DD-MM-YYYY agar tanggal ikut masuk ke Excel.")
    excel_bytes = build_lph_xlsx(export_report)
    date_label = export_report["date"].strftime("%Y%m%d") if export_report["date"] else "TANGGAL_BELUM_VALID"
    st.download_button(
        "Download LPH AR · Excel",
        data=excel_bytes,
        file_name=f"LPH_AR_{date_label}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        type="primary",
        use_container_width=True,
    )

    with st.expander("Lihat hasil pembacaan OCR untuk pemeriksaan"):
        st.caption(
            f"Tanggal: {parsed.get('date') or 'tidak terbaca'} · "
            f"Perspektif dikoreksi: {'Ya' if parsed.get('rectified') else 'Tidak'} · "
            f"Metode OCR: {parsed.get('preprocessing', '-')} / PSM {parsed.get('ocr_psm', '-')} · "
            f"Percobaan: {parsed.get('ocr_pass_count', 0)}"
        )
        st.code(parsed.get("raw_text", "Teks OCR kosong"), language="text")
        if parsed.get("candidate_summary"):
            st.dataframe(pd.DataFrame(parsed["candidate_summary"]), hide_index=True, use_container_width=True)

    st.caption(
        "Semua sel pada kolom NILAI dapat diedit. Perubahan nominal sumber akan menghitung ulang TOTAL OMSET, "
        "NILAI FAKTUR GIS, SISA SETOR, dan PARKIR. Nilai hasil rumus juga dapat diedit manual; "
        "perubahan sumber berikutnya akan menghitung ulang nilai tersebut."
    )
