# Anemos Outlook — Full Rebuild

Generator prakiraan harian Anemos Outlook. Desain poster memakai layout dan aset visual dari template Anemos yang sudah ada; data meteorologi dibaca dari CSV ensemble upstream.

## Struktur

```text
.github/workflows/generate-outlook.yml  # otomatisasi GitHub Actions
data/forecast.csv                       # snapshot CSV; diperbarui workflow
docs/output/                            # PNG 1080 × 1920
index.html                              # generator web + desain poster
scripts/render_posters.py               # renderer otomatis Chromium
requirements.txt
```

## Jalankan lokal

```bash
pip install -r requirements.txt
python -m playwright install chromium
python -m http.server 8000
```

Buka `http://localhost:8000/`. Pilih lokasi dan tanggal, lalu tekan **Unduh PNG**.

Untuk membuat file PNG otomatis dari terminal (server lokal dijalankan oleh script):

```bash
python scripts/render_posters.py --date 2026-12-21 --locations dago jatinangor
```

## Publish generator with GitHub Pages

1. Upload the project files to the root of the `main` branch.
2. In GitHub, open **Settings → Pages**.
3. Under **Build and deployment**, choose **Deploy from a branch**.
4. Select branch `main` and folder `/ (root)`, then save.
5. Open the published Pages URL.

The web generator reads `data/forecast.csv`. If GitHub Pages has just been enabled, allow a short time for the first deployment.

## GitHub Actions

Workflow berjalan tiap jam pada menit ke-17 UTC dan dapat dijalankan manual melalui **Actions → Generate Anemos Outlook → Run workflow**. Jika input tanggal kosong, workflow menggunakan tanggal WIB saat dijalankan. Workflow mengunduh CSV terbaru dari sumber upstream, lalu membuat poster untuk Dago dan Jatinangor apabila lima jam target tersedia.

## Data dan interpretasi

Kolom probabilitas yang digunakan: `%cerah`, `%cerah_berawan`, `%berawan`, `%hujan_ringan`, `%hujan_sedang`, `%hujan_lebat`. Renderer menampilkan maksimal tiga probabilitas terbesar yang nilainya lebih dari 0,4%. Parameter tambahan yang ditampilkan adalah suhu udara, kelembapan relatif, dan indeks panas beserta error/uncertainty dari CSV.

Label `Keyakinan` menggunakan `confidence_label` dan `confidence_score` dari sumber. Tidak ada label `Safe/Caution` karena CSV tidak menyediakan variabel status keselamatan tervalidasi. `rain_mean` tersedia di CSV tetapi tidak ditambahkan ke poster agar susunan visual asli tetap terjaga.

Forecast merupakan keluaran ensemble/model, bukan observasi real-time. Interpretasikan sebagai prakiraan eksperimental sesuai disclaimer pada poster.
