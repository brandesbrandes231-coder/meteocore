# Anemos Outlook — Revisi 2

Generator berbasis GitHub Actions yang memakai PNG master dari desain Canva yang diberikan. Ukuran master 1080×1920; halaman 143 dipakai untuk Dago/Bandung dan halaman 144 untuk Jatinangor.

## Struktur
- `assets/templates/143.png` — master poster Dago/Bandung.
- `assets/templates/144.png` — master poster Jatinangor.
- `assets/templates/17.png` — visual stock kategori cuaca.
- `data/forecast.csv` — sumber data prakiraan.
- `scripts/generate.py` — mesin render poster.
- `.github/workflows/generate-outlook.yml` — workflow GitHub Actions.

## Menyiapkan repository
1. Upload seluruh isi folder ini ke root repository GitHub.
2. Isi `data/forecast.csv` dengan CSV Anemos. Header minimal yang dipakai:
   `location_name,location_slug,target_date,jam,dominant_category,temp_mean,temp_error,rh_mean,rh_error,heat_index_mean,heat_index_error,%cerah,%cerah_berawan,%berawan,%hujan_ringan,%hujan_sedang,%hujan_lebat,%hujan_petir`
3. Pastikan ada tepat lima baris per lokasi dan tanggal: `10:00,13:00,16:00,19:00,22:00`.
4. Buka tab **Actions** → **Generate Anemos Outlook** → **Run workflow**.
5. Pilih tanggal dan lokasi. Hasil ada di `docs/output/`.

## Catatan presisi
- Background, logo, pola, grid, footer, dan identitas visual berasal dari ekspor master Canva yang diunggah.
- Data teks di area prakiraan ditimpa secara programatis. Karena ZIP tidak memuat font asli Canva sebagai file font, renderer memakai DejaVu Sans sebagai fallback. Untuk kesamaan font 100%, file font resmi perlu disediakan.
- Kategori ikon yang tidak tersedia dalam visual-stock page 17 menggunakan ikon kategori terdekat (Berawan) sebagai fallback; perlu diperluas bila seluruh variasi ikon harus identik.
- Status `Caution` menggunakan ambang sementara heat index 26.7°C; verifikasi terhadap aturan internal Anemos sebelum publikasi.
- Workflow cron berjalan setiap hari pukul 03:00 UTC (10:00 WIB). Ini hanya menjalankan generator dari CSV yang sudah ada; workflow ini belum mengambil data cuaca live.
