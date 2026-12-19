"""Streamlit UI for the Image to PDF module."""
from __future__ import annotations

import base64
import hashlib
from io import BytesIO

import streamlit as st
from PIL import Image, ImageOps

from modules.image_to_pdf import build_pdf, safe_pdf_filename


def _file_id(index: int, uploaded_file) -> str:
    digest = hashlib.sha1(uploaded_file.getvalue()).hexdigest()[:10]
    return f"{index}:{uploaded_file.name}:{digest}"


def _rotate_bytes(content: bytes, degrees: int) -> bytes:
    if degrees == 0:
        return content
    with Image.open(BytesIO(content)) as opened:
        image = ImageOps.exif_transpose(opened).convert("RGB")
        image = image.rotate(-degrees, expand=True)
        buffer = BytesIO()
        image.save(buffer, format="JPEG", quality=95, optimize=True)
        return buffer.getvalue()


def render_image_to_pdf() -> None:
    st.markdown("## Image to PDF")
    st.caption("Gabungkan beberapa foto menjadi satu PDF. Atur urutan, rotasi, ukuran kertas, dan kualitas sebelum mengunduh.")

    uploads = st.file_uploader(
        "Upload satu atau beberapa gambar",
        type=["jpg", "jpeg", "png", "webp"],
        accept_multiple_files=True,
        key="image_pdf_upload",
        help="Format yang diterima: JPG, JPEG, PNG, dan WEBP.",
    )
    if not uploads:
        st.info("Unggah satu atau beberapa gambar untuk mulai membuat PDF.")
        return

    all_ids = [_file_id(i, file) for i, file in enumerate(uploads)]
    signature = tuple(all_ids)
    if st.session_state.get("image_pdf_upload_signature") != signature:
        st.session_state["image_pdf_upload_signature"] = signature
        st.session_state["image_pdf_removed"] = set()
        st.session_state["image_pdf_order"] = list(all_ids)
        st.session_state["image_pdf_rotations"] = {}
        st.session_state.pop("image_pdf_result", None)

    by_id = {_file_id(i, file): file for i, file in enumerate(uploads)}
    removed = st.session_state.get("image_pdf_removed", set())
    available_ids = [item_id for item_id in all_ids if item_id not in removed]
    order = [item_id for item_id in st.session_state.get("image_pdf_order", []) if item_id in available_ids]
    order.extend(item_id for item_id in available_ids if item_id not in order)
    st.session_state["image_pdf_order"] = order

    if not order:
        st.warning("Semua gambar sudah dihapus dari daftar. Unggah gambar kembali untuk melanjutkan.")
        return

    st.markdown("### Susun halaman PDF")
    st.caption("Urutan dari atas ke bawah menjadi urutan halaman. Gunakan panah, rotasi, atau hapus gambar yang tidak diperlukan.")

    for idx, item_id in enumerate(list(order)):
        file = by_id[item_id]
        with st.container(key=f"image_item_{idx}"):
            cols = st.columns([3.4, 1.2, 0.8, 0.8, 0.9], vertical_alignment="center")
            with cols[0]:
                st.markdown(f"**Halaman {idx + 1}**")
                st.caption(f"{file.name} · {len(file.getvalue()) / 1024:.0f} KB")
            with cols[1]:
                rotation_value = st.selectbox(
                    "Rotasi",
                    [0, 90, 180, 270],
                    index=0,
                    format_func=lambda value: f"{value}°",
                    key=f"img_rotation_{item_id}",
                    label_visibility="visible",
                )
                st.session_state.setdefault("image_pdf_rotations", {})[item_id] = rotation_value
            with cols[2]:
                if st.button("↑", key=f"img_up_{item_id}", disabled=(idx == 0), help="Pindahkan ke atas"):
                    current_order = st.session_state["image_pdf_order"]
                    current_order[idx - 1], current_order[idx] = current_order[idx], current_order[idx - 1]
                    st.session_state["image_pdf_order"] = current_order
                    st.session_state.pop("image_pdf_result", None)
                    st.rerun()
            with cols[3]:
                if st.button("↓", key=f"img_down_{item_id}", disabled=(idx == len(order) - 1), help="Pindahkan ke bawah"):
                    current_order = st.session_state["image_pdf_order"]
                    current_order[idx + 1], current_order[idx] = current_order[idx], current_order[idx + 1]
                    st.session_state["image_pdf_order"] = current_order
                    st.session_state.pop("image_pdf_result", None)
                    st.rerun()
            with cols[4]:
                if st.button("Hapus", key=f"img_remove_{item_id}", help="Hapus gambar dari PDF"):
                    st.session_state["image_pdf_removed"].add(item_id)
                    st.session_state["image_pdf_order"] = [x for x in st.session_state["image_pdf_order"] if x != item_id]
                    st.session_state.pop("image_pdf_result", None)
                    st.rerun()

    st.markdown("### Pengaturan PDF")
    setting_a, setting_b, setting_c = st.columns(3)
    with setting_a:
        paper = st.selectbox("Ukuran kertas", ["A4", "A5", "Letter", "Original image"], key="image_pdf_paper")
    with setting_b:
        orientation = st.selectbox("Orientasi", ["Portrait", "Landscape"], key="image_pdf_orientation")
    with setting_c:
        fit_mode = st.selectbox(
            "Penyesuaian gambar",
            ["Contain", "Fill"],
            key="image_pdf_fit",
            help="Contain menjaga seluruh gambar tetap terlihat. Fill memenuhi bidang tetapi dapat memotong tepi gambar.",
        )

    setting_d, setting_e, setting_f = st.columns(3)
    with setting_d:
        margin_mm = st.select_slider("Margin", options=[0, 3, 5, 8, 12, 15], value=8, format_func=lambda value: f"{value} mm", key="image_pdf_margin")
    with setting_e:
        quality_label = st.selectbox("Kualitas gambar", ["Standard", "High"], key="image_pdf_quality")
        quality = 82 if quality_label == "Standard" else 95
    with setting_f:
        output_name = st.text_input("Nama file PDF", value="GTC_Dokumen", key="image_pdf_output_name")

    if paper == "Original image":
        st.caption("Pada mode Original image, ukuran halaman mengikuti dimensi foto. Orientasi kertas diabaikan.")

    current_order = st.session_state["image_pdf_order"]
    create_col, count_col = st.columns([2, 1])
    with create_col:
        create_clicked = st.button("Buat PDF & Preview", type="primary", use_container_width=True)
    with count_col:
        st.metric("Jumlah halaman", len(current_order))

    if create_clicked:
        try:
            ordered_files: list[tuple[str, bytes]] = []
            for item_id in current_order:
                file = by_id[item_id]
                degrees = st.session_state.get("image_pdf_rotations", {}).get(item_id, 0)
                content = _rotate_bytes(file.getvalue(), int(degrees))
                ordered_files.append((file.name, content))
            with st.spinner("Membuat dokumen PDF..."):
                pdf_bytes = build_pdf(
                    ordered_files,
                    paper=paper,
                    orientation=orientation,
                    margin_mm=margin_mm,
                    fit_mode=fit_mode,
                    quality=quality,
                )
            rotation_signature = tuple(
                (item_id, int(st.session_state.get("image_pdf_rotations", {}).get(item_id, 0)))
                for item_id in current_order
            )
            st.session_state["image_pdf_result"] = {
                "bytes": pdf_bytes,
                "filename": safe_pdf_filename(output_name),
                "source_ids": list(current_order),
                "settings": (paper, orientation, fit_mode, margin_mm, quality, output_name, rotation_signature),
            }
        except Exception as exc:
            st.error(f"PDF gagal dibuat: {exc}")

    result = st.session_state.get("image_pdf_result")
    rotation_signature = tuple(
        (item_id, int(st.session_state.get("image_pdf_rotations", {}).get(item_id, 0)))
        for item_id in current_order
    )
    settings_now = (paper, orientation, fit_mode, margin_mm, quality, output_name, rotation_signature)
    if result and result.get("source_ids") == list(current_order) and result.get("settings") == settings_now:
        st.markdown("### PDF Siap Dibuka")
        st.success(f"PDF berhasil dibuat · {len(result['bytes']) / 1024:.0f} KB · {len(current_order)} halaman")
        encoded = base64.b64encode(result["bytes"]).decode("ascii")
        open_col, download_col = st.columns(2, gap="small", vertical_alignment="center")
        with open_col:
            st.markdown(
                f'<a class="gtc-open-pdf" href="data:application/pdf;base64,{encoded}" target="_blank" rel="noopener">Buka PDF</a>',
                unsafe_allow_html=True,
            )
        with download_col:
            st.download_button(
                "Unduh PDF",
                data=result["bytes"],
                file_name=result["filename"],
                mime="application/pdf",
                type="primary",
                use_container_width=True,
                key="image_pdf_download_result",
            )
        st.caption("Gunakan Buka PDF untuk melihat hasilnya atau Unduh PDF untuk menyimpan langsung ke perangkat.")
