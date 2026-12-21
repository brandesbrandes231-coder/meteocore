# ANEMOS OUTLOOK — Meteorological Daily Brief

Generator poster prakiraan ensemble untuk Dago (Bandung) dan Jatinangor.

## Sumber data
CSV: https://raw.githubusercontent.com/Marcooo20-D/weather-forecast/gh-pages/ensemble_all_locations.csv

Data bukan observasi real-time. Poster berubah saat CSV sumber diperbarui. Field yang digunakan berasal langsung dari CSV: lokasi, tanggal, jam, kategori dominan, confidence, suhu, kelembapan, hujan, indeks panas, error ensemble, dan enam probabilitas cuaca.

## Otomatisasi
Workflow .github/workflows/generate-outlook.yml berjalan setiap jam dan dapat dijalankan manual dari tab Actions. Input tanggal kosong memilih tanggal terbaru di CSV.
Output:
- docs/output/anemos-dago-YYYY-MM-DD.png
- docs/output/anemos-jatinangor-YYYY-MM-DD.png

## Lokal
pip install -r requirements.txt
python -m playwright install chromium
python scripts/render_posters.py
python scripts/render_posters.py --date 2026-12-22

## GitHub Pages
Settings → Pages → Deploy from a branch → main → /(root). Buka URL Pages untuk memilih lokasi/tanggal, melihat poster, dan mengunduh PNG.

## Pedoman desain
Kanvas 1080 × 1920. Tidak memakai foto atau screenshot sebagai latar. Palet dan komposisi mengikuti arahan visual Anemos (navy, coral, biru muda, lavender, panel legenda). Referensi: https://www.canva.com/design/DAHeWfUoM_g/69w0v4B-nTC8cmGy6gT9Ug/edit

Catatan: file desain Canva privat belum dapat diakses langsung oleh GitHub Actions. Logo dan visual stock native Canva belum diekspor sebagai aset transparan. Renderer saat ini memakai mark dan ikon vektor sementara; untuk identik 1:1, ekspor elemen Canva (logo, hiasan, ikon) sebagai SVG/PNG transparan ke assets/ dan ganti komponen vektor sementara. Tidak menggunakan foto.

## Validasi
Poster dibuat hanya jika lima waktu 10:00, 13:00, 16:00, 19:00, 22:00 tersedia. ± dinormalisasi dari error CSV. Probabilitas diurutkan berdasarkan nilai terbesar.
