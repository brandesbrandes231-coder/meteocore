# METEOCORE — Scientific Weather Intelligence

Aplikasi dashboard prakiraan multi-lokasi berbasis CSV GitHub.

## Fitur versi awal
- Membaca CSV langsung dari GitHub Raw.
- Filter lokasi dan tanggal.
- Peta titik prakiraan (Leaflet + CARTO basemap).
- Snapshot suhu, RH, hujan, heat index.
- Grafik time-series.
- Visualisasi distribusi kategori cuaca dan confidence.
- Tabel data per jam.
- Responsive untuk desktop dan mobile.

## Menjalankan lokal
Karena browser dapat membatasi pembacaan file lokal, jalankan melalui static server:

```bash
python -m http.server 8000
```

Lalu buka http://localhost:8000

## Deploy publik dengan GitHub Pages
1. Buat repository baru, misalnya `meteocore`.
2. Upload `index.html` ke root repository.
3. Buka Settings → Pages.
4. Pada Build and deployment pilih Deploy from a branch.
5. Pilih branch `main`, folder `/ (root)`, lalu Save.
6. Tunggu deployment selesai. URL publik akan muncul di bagian Pages.

## Sumber data
`https://raw.githubusercontent.com/Marcooo20-D/weather-forecast/gh-pages/ensemble_all_locations.csv`

## Catatan ilmiah
- `confidence_score` diperlakukan sebagai confidence score dari pipeline sumber, bukan probabilitas hujan.
- Kolom error ditampilkan sebagai metadata error yang dilaporkan sumber; interpretasi statistiknya perlu dokumentasi pipeline.
- Satuan `rain_mean` belum diverifikasi dari dokumentasi sumber. UI sengaja tidak menambahkan satuan.
- Kategori cuaca dan persentase kategori ditampilkan sebagaimana disediakan dataset.
- Aplikasi ini bukan pengganti prakiraan/peringatan resmi BMKG.

## Teknologi
HTML, CSS, JavaScript, PapaParse, Chart.js, Leaflet.
