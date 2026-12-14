<<<<<<< HEAD
# FertiMap — Fertilizer Distribution Spatial Dashboard
Aplikasi Proyek 27 dengan Flask, MySQL, SQLAlchemy, Pandas, GeoPandas, Shapely, PyProj, Plotly, dan Bootstrap 5.

## Setup MySQL
```sql
CREATE DATABASE fertilizer_dashboard CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```
## Instalasi (Python 3.10–3.12 disarankan)
```bash
python -m venv .venv
.venv\\Scripts\\activate
pip install -r requirements.txt
```
Salin `.env.example` menjadi `.env`, sesuaikan password MySQL. Kemudian jalankan:
```bash
python run.py
```
Buka http://127.0.0.1:5000 lalu tekan **Isi Data Demo** untuk mencoba. Data demo sintetis, termasuk zona kotak buatan yang bukan batas administrasi resmi.

## Fitur
Dashboard KPI stok/penyaluran/rasio, peta lokasi gudang dan kios, choropleth, Sankey, bar chart, tren, halaman data master, import CSV dan GeoJSON.

## Format impor
Gudang CSV: `code,name,region_code,latitude,longitude,stock_ton`
Kios CSV: `code,name,region_code,latitude,longitude`
Distribusi CSV: `region_code,period,fertilizer_type,allocation_ton,demand_ton,distributed_ton`
GeoJSON: properti `region_code`, `region_name`; geometri Polygon/MultiPolygon dan CRS diketahui.

## Metodologi dan batasan
Rasio = penyaluran/kebutuhan × 100%. Buffer contoh 3 km menggunakan CRS UTM lokal dan merupakan jarak lurus, bukan waktu tempuh. Pada starter ini join statistik peta dilakukan berdasarkan `region_code`; lakukan validasi `gpd.sjoin` spasial terhadap koordinat titik dan polygon saat menyesuaikan dataset aktual. Tambahkan autentikasi, CSRF protection, validasi file lebih ketat, pagination, audit log, dan penanganan duplikasi sebelum deployment.
=======
# fertilizer_distribution_dashboard
>>>>>>> ac9d20e857cbf8eeeac7eaa43bbc555387407052
