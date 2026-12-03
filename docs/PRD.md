# Product Requirements Document: Weather Forecasting System

| Atribut | Nilai |
| --- | --- |
| Versi | 0.3 |
| Tanggal | 3 Desember 2026 |
| Status | Draf untuk validasi tim, disesuaikan dengan codebase |
| Target rilis | MVP v1.0, dalam tiga minggu proyek |
| Tim | Kevin (ML), Izzan (data dan database), Arkan (ML serving dan scheduler), Alif (frontend) |
| Kontrak teknis terkait | [`model_io.md`](model_io.md) |

Dokumen ini merapikan PRD v0.2 yang diberikan tim dan menyelaraskannya dengan repository saat ditinjau. Pernyataan **target** adalah persyaratan rilis, bukan klaim bahwa fitur sudah selesai. Status implementasi berasal dari pembacaan source, notebook, laporan CSV, dan keberadaan artefak; bukan hasil pengujian runtime atau deployment.

## 1. Ringkasan produk

Weather Forecasting System adalah dashboard publik untuk ringkasan cuaca harian dan prakiraan ML satu sampai tiga hari ke depan di Jakarta, Bandung, Surabaya, Medan, dan Makassar. Pengguna tidak perlu membuat akun.

Open-Meteo menyediakan data historis dan input cuaca terbaru. Model yang dilatih tim menghasilkan prakiraan; aplikasi tidak boleh menyamarkan forecast Open-Meteo atau data dummy sebagai prediksi ML tim.

Proyek ini menjadi portofolio end-to-end yang memperlihatkan alur pengumpulan data, pemodelan, evaluasi, inference, penyimpanan, API, dan dashboard online. Recruiter harus dapat membuka demo dan memahami bukti serta kontribusi tim dalam dua sampai lima menit.

### Tujuan

1. Merilis alur Data → Model → API → Dashboard yang benar-benar terhubung untuk lima kota.
2. Menyajikan evaluasi terhadap baseline dengan split waktu yang benar dan limitasi yang dijelaskan.
3. Menyediakan demo frontend, backend terdokumentasi, model beserta laporan evaluasi, dan README portofolio.
4. Menyelesaikan MVP dalam tiga minggu tanpa memperluas fitur di luar alur inti.

### Prinsip rilis

- Kualitas dan kebenaran data lebih penting daripada jumlah fitur.
- Kontrak JSON tidak berubah sepihak.
- Mock, dummy, estimasi harian, dan observasi historis dibedakan secara jujur.
- Tidak ada klaim model mengalahkan baseline atau layanan eksternal tanpa hasil evaluasi yang mendukung.
- Ketersediaan file model atau tampilan dashboard belum berarti integrasi end-to-end selesai.

## 2. Pengguna dan kebutuhan

| Persona | Kebutuhan utama | Hambatan yang perlu diatasi |
| --- | --- | --- |
| Mahasiswa atau pekerja di lima kota | Ringkasan hari ini, suhu, kelembapan, angin, tekanan, peluang dan jumlah hujan, serta tren yang cepat dibaca di HP atau laptop | Tampilan ramai, login wajib, satuan tidak jelas, sulit membedakan intensitas hujan |
| Technical recruiter atau hiring manager | Demo tanpa login, bukti model sendiri, evaluasi yang dapat diperiksa, pembagian kontribusi | Demo tidak berfungsi, API wrapper diberi label ML, klaim akurasi tanpa baseline, kontribusi kabur |

## 3. Kondisi codebase dan keputusan penyesuaian

### 3.1 Inventaris saat ini

| Area | Bukti di repository | Status dan gap |
| --- | --- | --- |
| Frontend | `frontend/package.json`, `frontend/src/App.tsx` | React 18, TypeScript, Vite 5, Tailwind CSS 3, Recharts 2; tidak memakai Next.js |
| Pemanggilan API | `frontend/src/lib/api.ts`, `frontend/src/hooks/useForecast.ts` | Client untuk `/cities`, `/weather/{city}`, `/forecast`, validasi respons, pembatalan request, serta mode mock tersedia |
| Dashboard | `frontend/src/components/`, termasuk `charts/ForecastCharts.tsx` | Ringkasan hari ini, prakiraan, grafik tren, perbandingan aktual-prediksi, model info, dan UI states tersedia pada source; integrasi live dan kualitas tampilan perlu diuji |
| Satuan | `frontend/src/lib/units.tsx` | Dukungan °C/°F sudah ada; dipertahankan sebagai fitur tambahan, bukan alasan menunda integrasi P0 |
| Backend | `backend/app/main.py`, `backend/app/routers/forecast.py` | FastAPI menyediakan `/forecast`, `/health`, dan `/internal/update`; `/cities` serta `/weather/{city}` belum tersedia |
| Serving | `backend/app/services/ml_service.py` | Masih `DummyBaseline` versi `0.1`; loader hanya menandai placeholder siap, bukan memuat bundle ML |
| Data dan database | Belum ada modul provider cuaca, repository database, atau migrasi pada backend yang ditinjau | Integrasi Open-Meteo, PostgreSQL, cache, dan `get_recent_weather(city)` masih menjadi pekerjaan inti |
| Pipeline ML | `ml/notebooks/01_collect.ipynb` sampai `05_modeling.ipynb` | Notebook pengumpulan, pembersihan, EDA, baseline, dan modeling tersedia |
| Fitur dan inference ML | `ml/src/features.py`, `ml/src/inference.py` | Modul bersama, direct multi-horizon, two-stage rain, loader joblib, dan self-check tersedia; backend belum menggunakannya |
| Artefak model | `ml/models/weather_model.joblib` | File tersedia, ukuran 18.738 byte saat ditinjau; keberhasilan load dan konsumsi RAM belum diverifikasi |
| Evaluasi | `ml/reports/*_experiments.csv`, `baseline_metrics.csv`, `figures/` | Laporan eksperimen tersedia; evaluasi final, validitas CV, breakdown lengkap, dan pembanding Open-Meteo belum dinyatakan selesai |
| Pengujian backend | `backend/tests/test_forecast.py` | Ada tujuh fungsi tes untuk perilaku dummy; bukan bukti paritas terhadap ML asli |
| Operasional | CORS pada `backend/app/main.py`, secret pada router internal | Cron eksternal, rate limiting, logging operasional, dan pemeriksaan database belum lengkap |
| Dokumentasi | `README.md`, `frontend/README.md`, `docs/model_io.md` | Kontrak model tersedia; README backend masih berfokus minggu pertama dan README frontend tertinggal dari source |

### 3.2 Pendekatan yang dipakai dalam PRD

Pertahankan codebase dan kontrak yang sudah ada, lalu tutup gap menuju target produk. Migrasi ke Next.js tidak diperlukan untuk MVP. Menurunkan target menjadi aplikasi dummy juga tidak memenuhi tujuan portofolio.

Penyesuaian dari draf sebelumnya:

- Stack frontend ditetapkan sebagai React + TypeScript + Vite, mengikuti implementasi.
- Environment frontend memakai `VITE_API_BASE_URL` dan `VITE_USE_MOCK`, bukan `NEXT_PUBLIC_API_URL`.
- Nama model mengikuti metadata bundle yang benar-benar digunakan. Notebook ekspor menuliskan `WeatherML-v1 (Hybrid Linear/Tree)` versi `1.0`; nama ini belum dibuktikan melalui load artefak dalam peninjauan ini.
- LightGBM tetap kandidat eksperimen, bukan pemenang yang diwajibkan. Laporan regresi yang ada justru mencatat CV MAE suhu lebih kecil untuk Linear Regression pada ketiga horizon.
- Opsi A sudah direpresentasikan oleh kode ML: suhu, kelembapan, dan angin diregresikan, sedangkan hujan memakai classifier dan regressor. Persetujuan final tim tetap dicatat pada kickoff.
- Target provider tetap minimum 14 hari kronologis. Batas teknis delapan baris pada inference saat ini bukan pengganti persyaratan provider.

## 4. Ruang lingkup

### Wajib dalam MVP

- Lima kota dan timezone yang terkunci.
- Ringkasan cuaca harian hari ini dari Open-Meteo dengan cache PostgreSQL.
- Prediksi ML satu sampai tiga hari ke depan.
- Penyimpanan data harian dan prediksi untuk grafik serta evaluasi.
- Grafik tren suhu, curah hujan, kelembapan, dan aktual dibanding prediksi.
- Loading, pesan cold start, empty state, error state, dan retry.
- API publik, Swagger, health check, CORS, logging, rate limiting sederhana.
- Update harian melalui scheduler eksternal dengan endpoint internal ber-token.
- Deployment, evaluasi model, tes paritas, dan dokumentasi portofolio.

### Di luar ruang lingkup

Hourly forecast, forecast tujuh hari, LSTM, Prophet, ARIMA, retraining otomatis, akun pengguna, peta interaktif, geolocation, alerts, notifikasi, favorit, dan histori pencarian.

Variabel feels like, arah angin, UV index, sunrise/sunset, dan AQI tidak ditambahkan ke kontrak. Perbandingan antarkota dan rekomendasi aktivitas bukan persyaratan rilis.

Toggle °C/°F boleh dipertahankan karena sudah ada. API tetap °C dan pekerjaan bonus tidak mendahului P0 atau P1.

## 5. Kebutuhan fungsional dan acceptance criteria

P0 adalah blocker rilis. P1 ditargetkan selesai sebelum feature freeze dan termasuk definisi selesai MVP. P2 tidak memblokir rilis.

### F-01. Memilih atau mencari kota

**Prioritas:** P0. **PIC:** Izzan (API), Alif (UI).

Sebagai pengguna, saya ingin memilih salah satu dari lima kota agar seluruh dashboard sesuai lokasi pilihan saya.

- Jakarta menjadi pilihan awal.
- `GET /cities` mengembalikan tepat lima kota beserta koordinat dan timezone yang terkunci.
- Daftar utama berasal dari API. Daftar lokal frontend boleh menjadi fallback navigasi, bukan bukti bahwa endpoint live berfungsi.
- Pergantian kota memperbarui ringkasan, prakiraan, dan grafik tanpa menampilkan respons lama sebagai data kota baru.
- Nama kota diterima tanpa membedakan kapitalisasi; kota di luar daftar menghasilkan HTTP 404.
- Makassar menggunakan `Asia/Makassar`, kota lainnya `Asia/Jakarta`.

### F-02. Ringkasan cuaca hari ini

**Prioritas:** P0. **PIC:** Izzan (API/cache), Alif (UI).

Sebagai pengguna, saya ingin melihat gambaran cuaca harian hari ini dan memahami sumbernya.

- UI berlabel `Ringkasan Cuaca Hari Ini`, bukan kondisi real-time.
- Sumber data adalah `today` dari `GET /weather/{city}`, bukan `forecast[0]`.
- UI menampilkan suhu rata-rata, maksimum, minimum (°C), kelembapan (%), angin maksimum harian (km/h), tekanan permukaan (hPa), dan curah hujan (mm).
- `today.date` sesuai tanggal lokal kota. Data hari ini dari Forecast API dijelaskan sebagai estimasi agregat harian, bukan observasi final.
- Data hilang tidak diganti nol atau data contoh tanpa pemberitahuan. Jika ringkasan hari ini tidak valid, tampilkan error yang jelas.

### F-03. Prakiraan ML satu sampai tiga hari

**Prioritas:** P0. **PIC:** Kevin (model), Arkan (serving), Alif (UI).

Sebagai pengguna, saya ingin melihat prakiraan besok, lusa, dan tiga hari ke depan dari model tim.

- `GET /forecast?city=&days=3` memakai `ml.src.inference.predict` dengan input cuaca terbaru, bukan `predict_dummy`.
- `days` menerima integer 1–3, default 3; nilai tidak valid menghasilkan HTTP 422.
- Respons valid berisi tepat sejumlah hari yang diminta, berurutan, dengan tanggal target yang benar.
- Setiap hari berisi suhu rata-rata, probabilitas hujan, curah hujan, kelembapan, angin, dan salah satu dari empat kondisi resmi.
- Probabilitas tetap 0–1 di API dan dikonversi menjadi persen di UI.
- `model_info` mencerminkan bundle aktif. Nama model tidak di-hardcode sebagai LightGBM atau disimpulkan dari status HTTP.
- Mock frontend dan dummy backend hanya untuk pengembangan; keduanya tidak boleh disajikan sebagai ML produksi.

### F-04. Grafik interaktif

**Prioritas:** P1. **PIC:** Alif (UI), Izzan (aktual), Arkan (prediksi tersimpan).

Sebagai pengguna, saya ingin membaca tren dan membandingkan prediksi dengan nilai aktual pada tanggal yang sama.

- Recharts menampilkan tren suhu, curah hujan, dan kelembapan dengan tanggal, satuan, legenda, serta pembeda aktual dan prediksi.
- Grafik aktual-prediksi memakai pasangan data tanggal target yang sama, bukan membandingkan hari berbeda.
- Nilai histori yang belum tersedia dikirim sebagai `null`, bukan nol. Histori boleh berupa array kosong.
- Grafik perbandingan tampil jika ada minimal dua pasangan valid untuk setidaknya satu variabel; variabel tanpa pasangan cukup tidak diberi klaim kinerja.
- Jika pasangan belum cukup, tampilkan empty state. Backfill 7–14 hari boleh dipakai sebagai alternatif, asalkan prediksi out-of-sample dan diberi penjelasan sumbernya.
- MAE/RMSE pada dashboard berasal dari pasangan yang tersedia. Nilai tersebut bukan pengganti laporan test set per kota dan horizon.
- Untuk menghindari perbandingan ambigu, usulan MVP adalah memakai prediksi `t+1` untuk histori dashboard; kebijakan ini harus disepakati tim sebelum integrasi database.

### F-05. UI states dan responsivitas

**Prioritas:** P1. **PIC:** Alif.

- Loading menampilkan skeleton dan `Memuat server & model ML...`.
- Implementasi saat ini menampilkan pesan cold start tambahan setelah empat detik dan memiliki timeout request 70 detik; keduanya menjadi acuan pengujian integrasi.
- Error jaringan, timeout, respons tidak valid, dan server gagal menghasilkan pesan yang dapat dipahami beserta tombol `Coba lagi`.
- Forecast kosong dan histori belum cukup mempunyai empty state tersendiri.
- Dashboard berfungsi di HP dan desktop tanpa overflow horizontal; kontrol utama dapat digunakan lewat keyboard dan memiliki fokus terlihat.
- Pergantian kota cepat atau pembatalan request tidak mencampurkan data lintas kota.
- Timestamp UI tidak boleh menyebut jam render browser sebagai waktu pembaruan data. Jika waktu pembaruan belum tersedia dalam kontrak, tampilkan tanggal data atau ubah labelnya.

### F-06. Data pipeline, cache, persistence, dan scheduler

**Prioritas:** P0. **PIC:** Izzan (provider/database), Arkan (inference/scheduler).

- Provider mengambil tujuh variabel harian yang terkunci, memakai koordinat dan timezone eksplisit.
- `get_recent_weather(city)` mengembalikan minimal 14 hari kronologis menaik dengan kolom sesuai `docs/model_io.md`; tanggal tidak duplikat dan jendela fitur harus valid.
- Hari berjalan tersedia sebagai anchor `t` pada kondisi normal, sehingga target adalah besok sampai tiga hari ke depan.
- Data cuaca dan prediksi disimpan ke PostgreSQL. Cache memiliki aturan freshness yang terdokumentasi.
- Penyimpanan prediksi mempertahankan kota, tanggal asal prediksi, tanggal target, horizon, versi model, dan nilai prediksi agar evaluasi dapat ditelusuri.
- Update ulang bersifat idempoten untuk identitas prediksi yang sama. Data parsial atau proses gagal tidak menghapus hasil valid sebelumnya.
- Cron eksternal harian memanggil `POST /internal/update` untuk lima kota dengan `X-Scheduler-Secret`; proses tidak bergantung pada cron in-process pada hosting yang tidur.
- Secret tidak ada atau salah menghasilkan HTTP 401. Secret hanya disimpan di backend dan scheduler.
- Endpoint tidak mengklaim kelima kota berhasil diperbarui jika terjadi kegagalan sebagian. Kegagalan dicatat dan tidak disamarkan sebagai sukses.
- `/health` memeriksa kesiapan database dan model asli, bukan flag dummy.
- CORS, logging kegagalan upstream/inference/database, dan rate limiting sederhana tersedia tanpa membocorkan secret.

### F-07. Satuan suhu

**Prioritas:** P2. **PIC:** Alif.

- Konversi °C/°F hanya pada frontend dan konsisten di kartu, grafik, tooltip, serta metrik error suhu.
- Payload API dan penyimpanan tetap °C.
- Fitur yang sudah ada diperiksa regresinya; tidak diperluas sebelum kebutuhan inti selesai.

## 6. Alur pengguna

```text
Buka dashboard, Jakarta dipilih
  → GET /cities
  → GET /weather/Jakarta + GET /forecast?city=Jakarta&days=3
  → loading / informasi cold start
  → ringkasan hari ini + kartu prakiraan + grafik + info model

Pilih kota lain
  → batalkan respons kota sebelumnya yang tidak relevan
  → muat data kota terpilih sesuai timezone

Permintaan gagal
  → error atau empty state sesuai penyebab
  → Coba lagi
```

Komposisi mengikuti komponen yang sudah ada di `frontend/src/App.tsx`. PRD ini tidak meminta redesign visual. Referensi Penpot disebut dalam README frontend, tetapi tautan desain final belum dicantumkan dan harus dilengkapi Alif.

## 7. Arsitektur dan kontrak data

### 7.1 Stack dan alur target

| Lapisan | Teknologi atau keputusan |
| --- | --- |
| Data training | Open-Meteo Archive API, sekitar lima tahun historis |
| Data inference | Open-Meteo Forecast API, `past_days=14`, `forecast_days=1` |
| ML | Python, pandas, numpy, scikit-learn; LightGBM/XGBoost sebagai kandidat |
| Artefak dan modul bersama | `ml/models/weather_model.joblib`, `ml/src/features.py`, `ml/src/inference.py` |
| Backend | FastAPI, Pydantic, PostgreSQL |
| Frontend | React, TypeScript, Vite, Tailwind CSS, Recharts |
| Deployment target | Vercel untuk frontend; Render/Railway untuk backend; Supabase/Neon untuk PostgreSQL |
| Scheduler target | GitHub Actions harian atau scheduler eksternal setara yang tetap berjalan saat backend tidur |

```text
Archive API → notebook training/evaluasi → bundle joblib
                                           ↓
Forecast API → provider/cache PostgreSQL → shared features + inference
                                           ↓
                              prediksi tersimpan di PostgreSQL
                                           ↓
                               FastAPI → dashboard React/Vite
```

Provider database dan pilihan hosting final belum terbukti dikonfigurasi dalam repository. Tidak ada migrasi stack yang diperlukan oleh PRD ini.

### 7.2 Kota dan timezone

| Kota | Latitude | Longitude | Timezone |
| --- | --- | --- | --- |
| Jakarta | -6.2088 | 106.8456 | `Asia/Jakarta` |
| Bandung | -6.9175 | 107.6191 | `Asia/Jakarta` |
| Surabaya | -7.2575 | 112.7521 | `Asia/Jakarta` |
| Medan | 3.5952 | 98.6722 | `Asia/Jakarta` |
| Makassar | -5.1477 | 119.4327 | `Asia/Makassar` |

### 7.3 Variabel provider dan pemetaan API

| Input Open-Meteo | Output ringkasan | Satuan |
| --- | --- | --- |
| `time` | `date` | `YYYY-MM-DD`, tanggal lokal kota |
| `temperature_2m_mean` | `temperature_mean` | °C |
| `temperature_2m_max` | `temperature_max` | °C |
| `temperature_2m_min` | `temperature_min` | °C |
| `precipitation_sum` | `precipitation_mm` | mm |
| `relative_humidity_2m_mean` | `humidity` | % |
| `wind_speed_10m_max` | `wind_speed` | km/h |
| `surface_pressure_mean` | `surface_pressure` | hPa |

Input fungsi ML tetap memakai nama kolom mentah, dengan `time` dinormalisasi menjadi `date`. Nama ringkasan API tidak diteruskan langsung sebagai kolom input model.

### 7.4 Kontrak endpoint publik

Contoh di bawah adalah ilustrasi struktur, bukan data produksi atau bukti akurasi. Nama, satuan, dan struktur mengikuti permintaan tim. `docs/model_io.md` tetap menjadi rujukan teknis ML; perubahan keduanya harus disepakati bersama.

#### `GET /cities`

```json
{
  "cities": [
    {"city": "Jakarta", "latitude": -6.2088, "longitude": 106.8456, "timezone": "Asia/Jakarta"},
    {"city": "Bandung", "latitude": -6.9175, "longitude": 107.6191, "timezone": "Asia/Jakarta"},
    {"city": "Surabaya", "latitude": -7.2575, "longitude": 112.7521, "timezone": "Asia/Jakarta"},
    {"city": "Medan", "latitude": 3.5952, "longitude": 98.6722, "timezone": "Asia/Jakarta"},
    {"city": "Makassar", "latitude": -5.1477, "longitude": 119.4327, "timezone": "Asia/Makassar"}
  ]
}
```

#### `GET /weather/{city}`

```json
{
  "location": {"city": "Jakarta", "latitude": -6.2088, "longitude": 106.8456, "timezone": "Asia/Jakarta"},
  "today": {
    "date": "2026-12-02",
    "temperature_mean": 27.9,
    "temperature_max": 31.4,
    "temperature_min": 25.5,
    "precipitation_mm": 5.3,
    "humidity": 84,
    "wind_speed": 8.1,
    "surface_pressure": 1010.6
  },
  "recent_history": [
    {
      "date": "2026-12-01",
      "actual_temperature": 27.7,
      "predicted_temperature": 28.0,
      "actual_precipitation_mm": 12.8,
      "predicted_precipitation_mm": 9.4,
      "humidity": 86
    }
  ]
}
```

`recent_history` berurutan menaik. Field nilai histori boleh `null` jika aktual atau prediksi belum tersedia, sesuai tipe frontend saat ini; `today` harus lengkap. Data aktual historis tidak boleh diisi dengan prediksi lalu tetap diberi label aktual.

#### `GET /forecast?city=Jakarta&days=1`

```json
{
  "location": {"city": "Jakarta", "latitude": -6.2088, "longitude": 106.8456},
  "forecast": [
    {
      "date": "2026-12-03",
      "temperature": 28.1,
      "rain_probability": 0.65,
      "precipitation_mm": 6.4,
      "humidity": 82,
      "wind_speed": 11.2,
      "weather_condition": "Rainy"
    }
  ],
  "model_info": {"name": "LightGBM", "version": "1.0"}
}
```

Contoh satu hari memakai `days=1`; `days=3` harus menghasilkan tiga item. `LightGBM` pada contoh hanya ilustrasi dari kontrak awal, bukan nama wajib bundle produksi. `location` forecast tidak menambahkan timezone secara sepihak.

#### `GET /health`

Target respons sehat:

```json
{"status": "ok", "database": "connected", "model_loaded": true}
```

Saat dependency wajib tidak siap, layanan tidak boleh tetap mengklaim siap. Usulan kontrak operasional adalah HTTP 503 dengan informasi dependency yang gagal tanpa detail sensitif. Bentuk respons gagal perlu disepakati bersama.

#### `POST /internal/update`

- Header wajib: `X-Scheduler-Secret`.
- Status HTTP 401 jika secret tidak valid.
- Respons sukses mempertahankan struktur backend yang sudah ada: `status`, `updated_cities`, `message`.
- Keberhasilan berarti refresh dan penyimpanan benar-benar selesai, bukan sekadar memanggil fungsi dummy.
- Kontrak kegagalan sebagian dan kebijakan retry perlu dikunci sebelum scheduler diaktifkan.

### 7.5 Validasi dan kegagalan

| Kondisi | Perilaku target |
| --- | --- |
| `city` valid dengan variasi kapitalisasi | Diterima dan dikembalikan dengan nama kanonis |
| Kota di luar lima kota | HTTP 404 dengan pesan jelas |
| `days` hilang | Default 3 |
| `days` bukan integer atau di luar 1–3 | HTTP 422 |
| Secret scheduler salah atau tidak ada | HTTP 401 |
| Model, upstream, atau database tidak dapat memenuhi request | Error eksplisit; tidak mengganti hasil dengan dummy diam-diam |
| Riwayat prediksi belum ada | Respons cuaca tetap valid dengan histori kosong/null yang sesuai |

## 8. Persyaratan ML dan validitas ilmiah

### 8.1 Strategi model

- Gunakan model global lintas lima kota, bukan lima pipeline kota yang terpisah.
- Direct multi-horizon untuk `t+1`, `t+2`, `t+3`.
- Bundle berisi lima kelompok target pada tiga horizon: suhu, kelembapan, angin, klasifikasi hujan, dan regresi hujan.
- Semua feature engineering training dan serving memakai `ml/src/features.py`, termasuk urutan kolom fitur.
- Fitur mencakup cuaca anchor, lag 1/2/3/7, rolling 3/7, fitur kalender, dan lokasi sebagaimana kode saat ini.
- Bandingkan Linear Regression, Random Forest, LightGBM, dan XGBoost untuk regresi; klasifikasi juga mencakup Logistic Regression yang sudah ada di notebook.
- Pilih model berdasarkan validasi, bukan hasil test set. Tidak wajib memakai algoritme yang sama untuk setiap target/horizon.

### 8.2 Hujan dan kondisi cuaca

Hari hujan didefinisikan sebagai `precipitation_sum >= 1.0 mm`.

- Stage 1 memprediksi probabilitas hujan.
- Stage 2 dilatih pada hari hujan.
- Sesuai inference saat ini, probabilitas di bawah 0,50 menghasilkan `precipitation_mm=0.0`; jika lolos threshold, prediksi jumlah dibatasi minimal 1,0 mm.
- Efek pembulatan probabilitas dan threshold harus sama saat evaluasi dan serving.

| Kondisi API | Aturan |
| --- | --- |
| `Heavy Rain` | Probabilitas ≥ 0,50 dan curah hujan ≥ 20,0 mm |
| `Rainy` | Probabilitas ≥ 0,50 dan curah hujan < 20,0 mm |
| `Cloudy` | Probabilitas ≥ 0,25 dan < 0,50 |
| `Clear` | Probabilitas < 0,25 |

Kategori ini adalah aturan produk berbasis output hujan, bukan prediksi tutupan awan terpisah atau klasifikasi resmi peringatan cuaca.

### 8.3 Evaluasi

- Gunakan chronological train/test split dengan target training tidak melampaui batas test.
- Cross-validation berbasis waktu harus menjaga seluruh kota pada tanggal yang sama dalam partisi yang sama, serta mencegah target training memasuki periode validasi untuk setiap horizon.
- Notebook saat ini memakai `TimeSeriesSplit(n_splits=5)` pada baris terurut. Keberadaan split tersebut saja belum membuktikan bebas leakage pada batas tanggal/horizon; pemeriksaan ini wajib sebelum laporan final.
- Baseline persistence dan klimatologi dihitung tanpa memakai informasi test untuk fitting.
- Laporkan suhu: MAE dan RMSE per kota dan horizon.
- Laporkan klasifikasi hujan: F1, PR-AUC, dan pemeriksaan kalibrasi, termasuk Brier score atau reliability plot.
- Laporkan jumlah hujan: MAE dan RMSE end-to-end pada semua hari, bukan hanya hari hujan. Jangan gunakan MAPE.
- Sertakan evaluasi kelembapan dan angin karena keduanya keluaran ML produk.
- Dokumentasikan periode data, batas split, metode pemilihan model, seed, dan preprocessing.
- Klaim mengalahkan baseline harus menyebut target, horizon, metrik, dan cakupan kota; kegagalan pada subset tetap dilaporkan.

Target keberhasilan adalah melampaui kedua baseline pada test kronologis. Jika target belum tercapai, tim harus memperbaiki model atau menyetujui perubahan kriteria rilis secara eksplisit, bukan menghapus hasil yang buruk.

### 8.4 Pembanding Open-Meteo

Bandingkan forecast ML dan forecast Open-Meteo untuk kota, tanggal target, horizon, satuan, serta waktu penerbitan yang sebanding. Archive actual tidak boleh diperlakukan sebagai forecast eksternal.

Laporan mencantumkan asal forecast pembanding, periode yang tersedia, dan error per kota/bulan. Jika forecast historis yang sebanding belum ada, kumpulkan secara prospektif dan nyatakan hasil pembanding belum tersedia. Jangan mengklaim model lebih baik dari Open-Meteo sebelum evaluasi tersebut selesai.

### 8.5 Fallback dan tanggal target

Inference saat ini membuang baris terakhir yang mengandung null, mencatat warning, lalu menghasilkan tanggal dari baris lengkap terakhir. Jika anchor mundur ke kemarin, hasil pertama menjadi hari ini, bukan besok.

Ini konflik nyata antara fallback teknis dan janji produk 1–3 hari ke depan. Fallback tidak boleh sekadar mengganti label tanggal karena horizon model ikut berubah.

Usulan aman untuk MVP: gunakan cache prediksi valid yang memang menargetkan besok sampai tiga hari ke depan; jika tidak tersedia, kembalikan error sementara yang jelas. Tim harus menyepakati perilaku final dan menyinkronkannya ke `docs/model_io.md` sebelum rilis. PRD ini tidak mengubah kode fallback yang ada.

### 8.6 Artefak, dependensi, dan paritas

- Target bundle ringkas; LightGBM `< 5 MB` bila dipilih, dengan batas maksimum final dalam rentang 20–50 MB yang perlu dikunci tim.
- Ukuran file di disk bukan bukti konsumsi RAM. Startup dan inference diuji pada batas hosting target.
- Versi dependensi ML backend harus sesuai environment pembuat bundle. `ml/requirements.txt` sudah berisi pin; backend saat ini belum memasukkan dependensi ML tersebut.
- Uji instalasi bersih dan load bundle untuk membuktikan pin dapat direproduksi.
- Bandingkan JSON hasil `predict(recent_df, city, days)` dan endpoint untuk input, anchor, versi model, serta pembulatan yang sama.
- Target paritas: 100% identik untuk kelima kota dan `days=1,2,3`, bukan hanya kesamaan nama field.

## 9. Kualitas layanan, konfigurasi, dan keamanan

| Area | Persyaratan |
| --- | --- |
| Ketersediaan | Frontend dan backend publik berfungsi untuk lima kota; cold start dikomunikasikan, bukan diklaim tidak ada |
| Integritas data | Upsert idempoten, prediksi dapat ditelusuri ke versi/horizon, dan kegagalan tidak merusak data valid |
| Cache | Freshness, jadwal pembaruan, dan perilaku saat cache kedaluwarsa didokumentasikan |
| Keamanan | Tidak ada kredensial dalam source, bundle frontend, log, atau dokumentasi; `.env.example` hanya placeholder |
| Scheduler | Secret hanya di server dan GitHub Actions secrets; request publik tidak dapat memicu refresh tanpa token |
| CORS | Origin lokal Vite dan domain frontend produksi diizinkan secara eksplisit |
| Abuse protection | Rate limiting sederhana dengan respons HTTP 429; ambang dan keterbatasan proses tunggal didokumentasikan |
| Observabilitas | Log mencakup kota, waktu, versi model, tahap gagal, dan hasil update, tanpa data rahasia |
| Aksesibilitas | Kontrol keyboard, fokus terlihat, label/satuan jelas, dan kontras terbaca |
| Dokumentasi | Swagger, panduan lokal, deployment, kontrak, evaluasi, limitasi, dan kontribusi tersedia |

Environment target:

| Lokasi | Variabel | Kegunaan |
| --- | --- | --- |
| Backend | `DATABASE_URL` | Koneksi PostgreSQL, hanya server-side |
| Backend dan scheduler | `SCHEDULER_SECRET` | Autentikasi refresh internal |
| Backend | `ALLOWED_ORIGINS` | Daftar origin frontend |
| Frontend | `VITE_API_BASE_URL` | Base URL backend publik |
| Frontend | `VITE_USE_MOCK` | `true` untuk demo lokal; `false` untuk integrasi produksi |

Open-Meteo tidak membutuhkan API key pada rancangan ini. Semua variabel `VITE_*` harus dianggap publik.

Client saat ini otomatis memakai mock jika base URL kosong, walaupun `VITE_USE_MOCK=false`. Checklist deployment wajib memeriksa keduanya dan memastikan tidak ada banner mode demo pada demo produksi ML. Default CORS backend saat ini `http://localhost:3000`, sedangkan panduan frontend memakai port 5173; konfigurasi lokal harus diselaraskan.

## 10. Pembagian tanggung jawab dan serah terima

| PIC | Tanggung jawab utama | Deliverable dan batas serah terima |
| --- | --- | --- |
| Kevin | Dataset, EDA, baseline, model, evaluasi, shared feature/inference | Bundle, dependensi terkunci, laporan, input fixture, `predict()`; tidak membuat preprocessing backend terpisah |
| Izzan | Provider Open-Meteo, kota, ringkasan, PostgreSQL/cache | `/cities`, `/weather/{city}`, `get_recent_weather(city)`, skema/migrasi dan penyimpanan data; antarmuka persistence disepakati dengan Arkan |
| Arkan | Load model, `/forecast`, orkestrasi update dan scheduler | Serving ML asli, penyimpanan prediksi lewat antarmuka data, health model, cron, tes paritas; tidak menduplikasi fitur Kevin |
| Alif | Dashboard, integrasi API, states, grafik, satuan, deployment frontend | UI terhubung backend produksi, validasi respons, label sumber, uji mobile/keyboard; tidak menghitung ulang prediksi ML |

Izzan dan Arkan menyepakati satu antarmuka penyimpanan agar tidak membuat dua implementasi database. Perubahan kontrak melibatkan PIC producer dan consumer.

## 11. Rencana tiga minggu berbasis gap saat ini

Tanggal kalender kickoff, feature freeze, dan rilis belum diisi tim. Milestone berikut relatif terhadap hari pertama proyek, bukan tiga minggu tambahan otomatis sejak dokumen ini dibuat.

| Fase | Target | Fokus sesuai kondisi repo |
| --- | --- | --- |
| Minggu 1, hari 1–7 | Kontrak dan fondasi terverifikasi | Validasi aset yang sudah ada; kunci `/cities`, `/weather`, fallback, histori dan database; pastikan UI mock dan endpoint dummy bekerja; jangan membangun ulang notebook/dashboard yang sudah tersedia |
| Minggu 2, hari 8–14 | Integrasi inti dan feature freeze | Model v1 diverifikasi paling lambat hari 10; provider dan PostgreSQL aktif; backend memakai inference asli; update tersimpan, cron aktif, dashboard memakai endpoint live; tutup seluruh P0/P1 |
| Minggu 3, hari 15–21 | Pengujian dan rilis | Paritas lima kota/horizon, pengujian tanggal dan cold start, validasi laporan ilmiah, deployment final, audit secret, README, kontribusi dan latihan demo |

Urutan dependensi:

```text
Kontrak + keputusan fallback/histori
  → provider + database
  → serving ML asli + persistence
  → dashboard live + cron
  → paritas + evaluasi + deployment
  → demo dan dokumentasi
```

Setelah feature freeze, hanya perbaikan bug, pengujian, dokumentasi, dan deployment yang dikerjakan. Fitur P2 tidak membuka ulang scope.

## 12. Pengujian dan metrik keberhasilan

| Area | Bukti yang wajib tersedia sebelum rilis |
| --- | --- |
| Kontrak API | Tes `/cities`, `/weather`, `/forecast` sesuai JSON, tipe, satuan, bounds, dan jumlah hari |
| Lima kota | Seluruh kota dapat dibuka lewat UI dan API; case-insensitive serta 404 untuk kota tidak didukung |
| Timezone/tanggal | Tes batas hari WIB/WITA, anchor hari ini, tanggal target, dan fallback saat hari berjalan null |
| Paritas | JSON API identik dengan fungsi ML untuk kelima kota × tiga pilihan horizon pada input tetap |
| Data provider | Minimum 14 hari, urutan benar, tanggal duplikat/hilang, null, timeout upstream, dan input tidak valid |
| Database/cache | Refresh ulang tidak menduplikasi hasil; versi/horizon tidak tertukar; outage dan cache usang tidak dilabeli data baru |
| Scheduler | Secret hilang/salah ditolak, pemanggilan valid memperbarui lima kota, kegagalan sebagian terlihat |
| Health | Model dan database sehat/gagal tercermin secara jujur; flag placeholder tidak cukup |
| Frontend | Loading, lambat, kosong, error, retry, ganti kota cepat, horizon, dan histori kurang dari dua pasangan |
| Responsif/aksesibilitas | Pemeriksaan HP dan desktop, overflow, keyboard, fokus, satuan serta label |
| Model | Laporan baseline dan model, validasi batas waktu CV/test, kalibrasi, breakdown kota/horizon, serta pembanding eksternal yang sah |
| Deployment/keamanan | URL live, CORS, fresh install/build, startup/load model, batas memori, dan pemeriksaan secret |

Metrik target:

- Kepatuhan kontrak 100% pada respons sukses yang diuji.
- Paritas output lokal/API 100% untuk fixture yang sama.
- Demo live untuk lima kota tanpa login dan tanpa dummy produksi.
- Bundle memenuhi batas ukuran yang disepakati dan tidak melampaui RAM hosting saat startup/inference.
- Laporan membandingkan kedua baseline; klaim performa mengikuti bukti, bukan target aspiratif.
- Tidak ada kredensial yang ter-commit.

Angka laporan CSV saat ini adalah hasil eksperimen yang tersimpan, bukan hasil yang dihitung ulang dalam penyusunan PRD. Tes dummy yang ada tetap berguna tetapi harus dilengkapi tes integrasi asli.

## 13. Risiko dan keputusan yang masih terbuka

| Risiko atau keputusan | Dampak | Mitigasi atau keputusan yang diperlukan | PIC |
| --- | --- | --- | --- |
| Backend masih dummy meskipun artefak tersedia | Demo keliru diklaim memakai ML | Hubungkan loader/predict asli; tes paritas dan metadata | Arkan, Kevin |
| Provider/database belum tersedia | Dashboard live gagal walau mock berhasil | Prioritaskan endpoint data, cache, dan persistence | Izzan |
| Fallback anchor mundur | Forecast hari ini diberi label besok | Kunci kebijakan cache valid atau error sementara; jangan menggeser tanggal saja | Kevin, Arkan, Izzan |
| CV multi-kota/horizon belum diverifikasi | Metrik validasi terlalu optimistis | Split berdasarkan tanggal dan purge target overlap | Kevin |
| Input hari berjalan adalah estimasi, training historis adalah data harian final | Pergeseran distribusi meskipun modul fitur sama | Jelaskan limitasi dan evaluasi prospektif; paritas kode bukan bukti tiadanya distribution shift | Kevin |
| Pin dependensi belum dibuktikan pada environment bersih | Joblib gagal dimuat | Verifikasi environment pembuat model, pin backend, dan load test | Kevin, Arkan |
| Hosting tidur atau kuota berubah | Update gagal/cold start panjang | Cron eksternal, retry yang terbatas, pemeriksaan paket hosting aktual | Arkan |
| Beberapa prediksi untuk tanggal yang sama | Grafik membandingkan horizon/versi berbeda | Sepakati histori t+1 dan kunci identitas record di database | Izzan, Arkan |
| Forecast pembanding historis belum tersedia | Klaim eksternal tidak dapat dibuktikan | Sumber historis yang sah atau pengumpulan prospektif dengan status belum selesai | Kevin |
| Timestamp UI saat ini berasal dari jam browser | Pengguna mengira data baru diperbarui | Gunakan tanggal data atau label waktu tampilan yang jujur | Alif |
| Batas bundle masih berupa rentang | Kriteria rilis ambigu | Tetapkan satu hard limit dalam rentang 20–50 MB dan uji RAM aktual | Kevin, Arkan |
| Cache TTL, jadwal cron, health gagal, dan update parsial belum terkunci | Perilaku operasional berbeda antaranggota | Dokumentasikan keputusan sebelum integrasi final | Izzan, Arkan |
| README tertinggal dan desain belum bertaut | Onboarding/demo tidak sesuai aplikasi | Perbarui panduan setelah integrasi, lengkapi tautan desain | Seluruh PIC |

Keputusan yang belum disetujui tidak dianggap perubahan kontrak. Sampai tim menyepakatinya, perilaku source yang dicatat dalam dokumen tetap merupakan kondisi saat ini, bukan rekomendasi yang sudah diterapkan.

## 14. Definition of Done untuk v1.0

- [ ] Semua P0 dan P1 memenuhi acceptance criteria; P2 tidak memblokir.
- [ ] Frontend publik menggunakan ketiga endpoint live dan tidak berada dalam mode mock.
- [ ] Backend melayani prediksi bundle ML asli untuk lima kota, bukan `DummyBaseline`.
- [ ] Provider, PostgreSQL, cache, penyimpanan prediksi, dan cron harian terhubung.
- [ ] Kontrak, validasi parameter, timezone, fallback, error, dan health sudah diuji.
- [ ] Paritas lokal/API terbukti untuk semua kota dan horizon.
- [ ] Evaluasi model dan baseline dapat direproduksi; hasil yang tidak memenuhi target tidak disembunyikan.
- [ ] Pembanding Open-Meteo dilaporkan secara sah, atau kekurangannya menjadi pengecualian rilis yang disetujui dan ditulis jelas.
- [ ] Dashboard memiliki states lengkap, grafik aktual-prediksi atau empty state, serta lolos pemeriksaan mobile dan keyboard.
- [ ] Tidak ada secret yang ter-commit atau masuk bundle frontend.
- [ ] Swagger dan README memuat cara menjalankan, konfigurasi, URL demo/API, arsitektur, evaluasi, limitasi, dan kontribusi setiap anggota.
- [ ] Keputusan terbuka yang memengaruhi kontrak sudah disepakati dan dokumen teknis disinkronkan.
- [ ] Bukti pengujian dan deployment ditautkan, bukan hanya pernyataan selesai.

## 15. Riwayat perubahan

| Versi | Tanggal | Catatan |
| --- | --- | --- |
| 0.1 | 2 Desember 2026 | Draf awal Kevin sebagaimana disebut dalam bahan PRD tim |
| 0.2 | 2 Desember 2026 | Kontrak data, daily summary, cron eksternal, ukuran bundle, empty state, validasi, dan environment diperjelas dalam bahan tim |
| 0.3 | 3 Desember 2026 | Diselaraskan dengan React/Vite, endpoint dummy backend, aset ML yang sudah tersedia, gap database/scheduler, bukti evaluasi, konflik fallback tanggal, dan kebutuhan tes integrasi |
