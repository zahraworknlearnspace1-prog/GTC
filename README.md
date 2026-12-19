# GACOAN TOOLS CLOSING (GTC)

**GTC** adalah aplikasi Streamlit dengan dua modul operasional. Tidak ada halaman Dashboard; pengguna langsung memilih modul melalui menu di sebelah kiri.

## Versi 1.5

Versi ini mengubah navigasi menjadi dua tombol besar pada sidebar maroon seperti referensi GPR, lalu menyajikan LPH AR sebagai satu tabel editable dua kolom yang bisa disalin dan ditempel. OCR kini meluruskan kertas, mengoreksi bayangan, membaca tanggal dan Total secara terpisah, merekonstruksi baris dari posisi kata, serta menguji beberapa varian gambar dan mode Tesseract. Nama metode panjang juga mentoleransi satu kesalahan karakter OCR yang umum pada foto buram tanpa mengubah mapping pembayaran resmi.

## Modul

### 1. Image to PDF

- Upload satu atau beberapa gambar (JPG, JPEG, PNG, WEBP).
- Mengubah urutan halaman, memutar gambar 0°, 90°, 180°, atau 270°, serta menghapus gambar dari daftar.
- Memilih ukuran A4, A5, Letter, atau ukuran asli gambar.
- Memilih orientasi Portrait/Landscape, margin, mode Contain/Fill, dan kualitas.
- Membuat PDF dan membukanya melalui tombol **Buka PDF**.
- Menyimpan hasil konversi langsung melalui tombol **Unduh PDF**.
- PDF tidak perlu disimpan ke GitHub atau database.

### 2. LPH AR

- Upload satu foto Payment Method Summary.
- OCR meluruskan perspektif kertas, meratakan bayangan, lalu membaca tanggal dan nominal melalui beberapa varian gambar dan mode segmentasi Tesseract.
- Parser mempertahankan nominal `0`, membedakan angka Qty dari nominal Total, dan memperbaiki beberapa kekeliruan karakter OCR yang umum, misalnya O/Q yang terbaca sebagai nol.
- Pembacaan dari beberapa varian gambar diperiksa dengan kecocokan jumlah metode terhadap Total struk dan kesepakatan hasil OCR. Jika suatu nominal tidak konsisten antarpembacaan, aplikasi memberi peringatan agar diperiksa.
- Metode pembayaran yang tidak termasuk mapping ditampilkan sebagai peringatan, bukan diabaikan diam-diam.
- Menyusun laporan sebagai satu tabel editable dua kolom (URAIAN dan NILAI); tabel mendukung salin/tempel dan pengeditan langsung.
- Nama outlet diisi manual.
- Jika tanggal pada foto tidak terbaca, kolom tanggal dibiarkan kosong dan tidak diganti diam-diam dengan tanggal hari ini.
- Seluruh nilai pada kolom NILAI dapat diedit. Baris sumber yang diedit akan menghitung ulang baris turunan; baris hasil perhitungan juga dapat dikoreksi manual.
- Jika metode pembayaran tidak ditemukan pada foto, nilai awalnya diisi 0. Bila jumlah metode tidak cocok dengan total pada foto, aplikasi memberi peringatan.
- Baris 19–23 tersedia untuk input manual.
- Baris **PARKIR** sama dengan Pendapatan Parkir.
- Tiga rekening ditampilkan pada bagian bawah laporan.
- Mengunduh hasil sebagai Excel dua kolom yang ringkas dengan format Rupiah dan warna pastel lembut.

## Pemetaan Payment Method Summary

| Baris LPH AR | Uraian | Sumber pada foto |
|---:|---|---|
| 6 | Tanggal | Tanggal pada foto |
| 7 | Omset Cash | CASH |
| 8 | Omset Go Resto | GOFOOD INT |
| 9 | Omset Grab | GRABFOOD INT |
| 10 | Omset Shopeepay | SHOPEEFOOD INT |
| 11 | Omset Qris Shopee | QRIS SHOPEE |
| 12 | Omset EDC | EDC |
| 13 | Omset Qris BNI | QRIS BNI |
| 14 | Omset Qris ESB | QRIS ESB ORDER |
| 15 | Omset Gopay | GOPAY |
| 16 | Omset Reservasi | RESERVASI |
| 17 | Omset Voucher | VOUCHER |
| 18 | TOTAL OMSET | Jumlah otomatis baris 7–17 |
| 19 | Complimen | Manual, awal 0 |
| 20 | Salah Input Nota | Manual, awal 0 |
| 21 | Reservasi | Manual, awal 0; tidak masuk rumus |
| 22 | Pendapatan Lain Lain | Manual, awal 0 |
| 23 | Pendapatan Parkir | Manual, awal 0 |
| 24 | NILAI FAKTUR PENJUALAN GIS | Hasil perhitungan, dapat diedit |
| 25 | SETOR OMSET 1 | Manual, awal 0 |
| 26 | SISA SETOR | Hasil perhitungan, dapat diedit |
| 27 | PARKIR | Sama dengan Pendapatan Parkir; dapat diedit |

## Rumus terbaru

- **B18** = `SUM(B7:B17)`
- **B24** = `B18-B19-B20+B22+B23`
- **B26** = `B7-B19-B20+B22+B23-B25-B23`
- **B27** = `B23`

Baris 21 tidak masuk ke rumus. Rumus Sisa Setor di atas sengaja mengikuti persis arahan terakhir: Pendapatan Parkir ditambahkan lalu dikurangi kembali karena juga ditampilkan terpisah pada baris PARKIR. Dengan demikian, komponen Parkir saling meniadakan dalam hasil Sisa Setor.

## Rekening yang ditampilkan

| Keterangan | Nomor rekening |
|---|---:|
| DISETORKAN KE REKENING (BRI) | 005101010101304 |
| DISETORKAN KE REKENING (BCA) | 3856151577 |
| (BRI KHUSUS PARKIR) | 3855758444 |
| NAMA REKENING | PESTA PORA ABADI |

## Identitas visual

- Sidebar maroon penuh dengan tombol navigasi teal seperti referensi GPR.
- Area konten utama putih dengan tabel ringkas dan garis pembatas halus.
- Footer pada sidebar: **Developed By Fatimah**.

## Menjalankan di komputer lokal

1. Ekstrak ZIP.
2. Pastikan Python 3.10 atau lebih baru tersedia.
3. Install Tesseract OCR. Di Ubuntu/Debian:

   ```bash
   sudo apt-get update
   sudo apt-get install -y tesseract-ocr tesseract-ocr-eng
   ```

   Di Windows, install Tesseract OCR dan pastikan executable `tesseract` masuk ke PATH.
4. Buka terminal di folder proyek:

   ```bash
   python -m venv .venv
   ```
5. Aktifkan virtual environment, lalu:

   ```bash
   pip install -r requirements.txt
   streamlit run app.py
   ```

## Deploy ke Streamlit Community Cloud

1. Buat repository GitHub, misalnya `TRIAL-GTC`.
2. Upload **seluruh isi folder proyek** ke root repository (bukan folder proyek sebagai satu folder bertingkat).
3. Hubungkan repository ke Streamlit Community Cloud.
4. Atur branch `main` dan **Main file path** `app.py`.
5. Klik Deploy. `packages.txt` meminta instalasi Tesseract OCR di server Linux.

## Privasi dan batasan uji coba

- Foto diproses sementara oleh server Streamlit agar OCR dan konversi dapat dijalankan. Aplikasi tidak menyimpan unggahan ke GitHub atau database secara permanen.
- Pembersihan file sementara dan cache mengikuti siklus sesi/platform hosting; jangan menganggap penghapusan terjadi seketika dari semua cache server.
- OCR tetap dapat keliru pada foto buram, terpotong, miring, terkena pantulan, atau angka yang tidak jelas. Total pembayaran dipakai sebagai pemeriksaan silang, tetapi bukan jaminan semua digit benar.
- Periksa seluruh nominal, terutama angka nol dan digit terakhir, sebelum digunakan untuk closing.
- OpenCV digunakan untuk mendeteksi batas kertas dan meluruskan foto; paket ini dipasang melalui requirements.txt.
- Versi ini belum terhubung ke sistem internal atau database outlet.
