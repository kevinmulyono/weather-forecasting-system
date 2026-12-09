# Weather Forecasting System — Indonesia (ML-Powered)

Aplikasi web prakiraan cuaca harian (**1–3 hari ke depan**) untuk **5 kota besar di Indonesia** (Jakarta, Bandung, Surabaya, Medan, Makassar) yang prediksinya dihasilkan oleh **model Machine Learning buatan sendiri** — bukan sekadar meneruskan data dari API pihak ketiga.

## Live Demo & Dokumentasi
- **Frontend Dashboard (Vercel):** https://weather-forecasting-system-9a2d.vercel.app/
- **Backend API & Swagger Docs (Render):** https://weather-forecasting-system-3ym7.onrender.com/docs
- **Spesifikasi Kontrak Model:** [docs/model_io.md](docs/model_io.md)
- **Laporan Evaluasi Lengkap:** [ml/reports/evaluasi_model.md](ml/reports/evaluasi_model.md)

---

## Arsitektur Sistem

```mermaid
flowchart LR
    OM["Open-Meteo API\n(Archive 5 Thn & Forecast past_days=14)"] -->|"Training offline"| ML_TRAIN["ML Pipeline (ml/)\n52 Fitur Kausal -> weather_model.joblib (16 KB)"]
    OM -->|"daily past_days=14 + cache"| BE_DATA["Backend Data (FastAPI + PostgreSQL Supabase)\nGET /cities, GET /weather/{city}, get_recent_weather()"]
    ML_TRAIN -->|"Monorepo import\nml.src.inference"| BE_ML["Backend ML Serving (FastAPI)\nGET /forecast, POST /internal/update"]
    BE_DATA -->|"recent_df (14 hari)"| BE_ML
    BE_ML -->|"Simpan prediksi"| DB[("Supabase PostgreSQL\ncities, weather_daily, predictions")]
    BE_DATA <--> DB
    GHA["GitHub Actions Cron Harian"] -->|"X-Scheduler-Secret"| BE_ML
    BE_DATA --> FE["Frontend Dashboard (React + Vite + Tailwind + Recharts)"]
    BE_ML --> FE
```

### Pembagian Peran Tim
| Anggota | Peran | Cakupan Utama |
| :--- | :--- | :--- |
| **Kevin** | Project Lead, Data Analyst & Data Scientist | Pengumpulan data 5 tahun, cleaning, EDA, feature engineering (`ml/src/features.py`), modeling, tuning, evaluasi vs baseline & Open-Meteo, `ml/src/inference.py`, backfill 14 hari |
| **Izzan** | Backend & Database (Cadangan Frontend) | Skema PostgreSQL Supabase & migrasi Alembic, integrasi Open-Meteo, caching, `get_recent_weather(city)`, `GET /cities`, `GET /weather/{city}`, deploy backend |
| **Arkan** | Backend & ML Integration | Integrasi `ml.src.inference`, endpoint `GET /forecast`, `POST /internal/update`, validasi kontrak JSON, tes paritas, scheduler cron harian |
| **Alif** | Frontend & UI/UX | Desain & dashboard React + Vite + Tailwind + Recharts, grafik tren & *Actual vs Predicted*, loading skeleton *cold start*, responsif, deploy Vercel |

---

## 1. Data, EDA, Model & Evaluasi (Kevin)

### A. Dataset & Pembersihan Data
- **Sumber Data:** Open-Meteo Historical Archive API (`2021-11-25` s.d. `2026-11-25`, **5 tahun penuh**).
- **Cakupan:** 5 kota dengan timezone lokal eksplisit (`Asia/Jakarta` untuk Jakarta, Bandung, Surabaya, Medan; `Asia/Makassar` untuk Makassar) → total **9.135 baris** (1.827 hari/kota).
- **Validasi Kualitas:** **0 missing values**, **0 duplikat**, **0 tanggal bolong**, **0 pelanggaran fisika** (`temp_min <= temp_mean <= temp_max`, `humidity 0–100%`, `precip >= 0`). Hujan ekstrem (`>= 50 mm`, 46 hari, puncak `114.1 mm` di Medan) dipertahankan sebagai kejadian cuaca nyata.

### B. Temuan Kunci EDA
| Pola Musiman Bulanan | Distribusi Hujan (*Zero-Inflated*) |
| :---: | :---: |
| ![Pola Musiman](ml/reports/figures/01_monthly_seasonality.png) | ![Distribusi Hujan](ml/reports/figures/02_rain_distribution.png) |

| Korelasi Antar Variabel | Autokorelasi Lag 1–7 Hari |
| :---: | :---: |
| ![Heatmap Korelasi](ml/reports/figures/03_correlation_heatmap.png) | ![Autokorelasi](ml/reports/figures/04_autocorrelation.png) |

- **Profil Iklim:** Jakarta, Bandung, Surabaya, dan Makassar bertipe **monsunal** (kemarau Jul–Sep, hujan Nov–Mar), sedangkan **Medan** bertipe **ekuatorial** (~91% hari hujan, rata-rata `12.54 mm/hari`). **Bandung** paling sejuk (`23.19 °C`) dengan tekanan permukaan rendah (`~933 hPa`) akibat elevasi dataran tinggi.
- **Sinyal Prediktif:** Kelembapan berkorelasi paling kuat dengan hujan (`+0.67` dengan `is_rain`). Suhu & kelembapan memiliki autokorelasi tinggi (`~0.84` di lag 1), sedangkan curah hujan cepat berubah (`~0.42`) dan sangat miring ke kanan (*zero-inflated*), yang menjadi dasar penggunaan **Two-Stage Rain Model** serta larangan memakai MAPE untuk hujan.

### C. Arsitektur Model & Anti-Leakage
- **Direct Multi-Horizon Global Model (Opsi A):** 15 sub-model (5 target × 3 horizon `t+1, t+2, t+3`) lintas 5 kota menggunakan **52 fitur kausal** di modul bersama [ml/src/features.py](ml/src/features.py) (lag 1/2/3/7 hari, rolling 3 & 7 hari, fitur kalender `sin/cos`, koordinat, dan one-hot 5 kota deterministik).
- **Two-Stage Rain (`>= 1.0 mm`):** Stage 1 (`LogisticRegression`) memprediksi `rain_probability`; Stage 2 (`Ridge` dengan transformasi **`log1p`/`expm1`**) dilatih khusus pada hari hujan. Jika `rain_probability < 0.50`, `precipitation_mm` diset `0.0`.
- **Anti-Leakage Ketat:** *Chronological split* (Train 4 tahun `target_date < 2025-11-26`, Test 1 tahun penuh `2025-11-26` s.d. `2026-11-25`), `TimeSeriesSplit` 5-fold CV untuk seleksi & tuning, `StandardScaler` di dalam `Pipeline`, dan 1 modul fitur bersama untuk training & inference (*zero training-serving skew*).
- **Bundle Final:** `LogisticRegression + Ridge` v1.1 (`ml/models/weather_model.joblib`, ukuran **16 KB** — sangat ringan untuk *cold start* free tier).

### D. Hasil Evaluasi: Baseline vs Model ML v1.1 vs Open-Meteo Forecast
Perbandingan terhadap Open-Meteo dilakukan secara adil menggunakan **Open-Meteo Previous Model Runs API** (`_previous_day1..3`) pada 1 tahun uji penuh (`1.810–1.820` sampel/horizon).

![Perbandingan Model vs Open-Meteo](ml/reports/figures/05_model_vs_openmeteo.png)
![Error Analysis & Kalibrasi](ml/reports/figures/06_error_analysis_and_calibration.png)

| Target | Horizon | Baseline Terbaik | **Model ML v1.1** | Open-Meteo Forecast (NWP) |
| :--- | :---: | :---: | :---: | :---: |
| **Suhu (°C) MAE / RMSE** | `t+1` | 0.494 / 0.648 | **0.469 / 0.601** | 0.465 / 0.614 |
| **Suhu (°C) MAE / RMSE** | `t+2` | 0.636 / 0.826 | **0.582 / 0.743** | 0.561 / 0.744 |
| **Suhu (°C) MAE / RMSE** | `t+3` | 0.702 / 0.919 | **0.632 / 0.807** | 0.619 / 0.819 |
| **Kelembapan (%) MAE** | `t+1 / t+3` | 3.29 / 4.95 | 3.13 / 4.44 | **2.85 / 4.13** |
| **Angin (km/h) MAE / RMSE** | `t+3` | 2.496 / 3.221 | **1.993 / 2.600** | 2.028 / 2.611 |
| **Hujan (mm) MAE / RMSE** | `t+1` | 4.891 / 8.660 | 4.145 / 7.107 | **3.795 / 7.060** |
| **Hujan (mm) MAE / RMSE** | `t+3` | 5.598 / 9.741 | **4.451 / 7.192** | 4.378 / 7.500 |
| **Hujan Klasifikasi F1** | `t+1 / t+3` | 0.855 / 0.857 | 0.877 / 0.865 | **0.894 / 0.873** |
| **Hujan PR-AUC / Brier** | `t+1` | 0.893 / — | **0.924 / 0.122** | — |

Model ML v1.1 **mengalahkan semua baseline di 100% metrik dan horizon**, memiliki probabilitas hujan yang terkalibrasi baik (`Brier 0.122`), serta mengalahkan RMSE suhu (`t+1..t+3`), angin (`t+3`), dan RMSE hujan (`t+3`) dari Open-Meteo. Analisis error per kota & per bulan selengkapnya ada di [ml/reports/evaluasi_model.md](ml/reports/evaluasi_model.md).

---

## 2. Backend & Database (Izzan)
- **Database:** PostgreSQL di Supabase menggunakan **SQLModel + Psycopg 3 + Alembic** (`backend/alembic/versions/0001_initial_schema.py`).
- **Tabel Utama:** `cities`, `weather_daily` (7 variabel harian identik dengan `docs/model_io.md` + constraint fisika), dan `predictions` (versioned per `origin_date`, `target_date`, `horizon 1–3`, `model_name`, `model_version`).
- **Keamanan DB:** Row Level Security (RLS) aktif dan akses `PUBLIC`/`anon`/`authenticated` dicabut pada semua tabel, sequence, dan `alembic_version`.
- **Detail & Daftar Endpoint Final:** Lihat [backend/README.md](backend/README.md) *(Izzan: lengkapi detail endpoint `/cities`, `/weather/{city}`, caching, dan link deploy saat selesai).*

---

## 3. Model Serving & Testing (Arkan)
- FastAPI memuat bundle `ml/models/weather_model.joblib` sekali saat startup (`lifespan`) dan mengekspos statusnya di `GET /health` bersama konektivitas database.
- `GET /forecast?city=Makassar&days=2` membaca 14 hari riwayat dari `weather_daily` atau provider sinkron `app.state.get_recent_weather(city)`. Model Kevin menghasilkan JSON yang divalidasi dengan `ForecastResponse`. Setiap horizon disimpan ke `predictions` melalui PostgreSQL UPSERT pada `uq_predictions_identity`.
- `POST /internal/update` menjalankan alur yang sama untuk lima kota dalam satu transaksi. Kesalahan DB, provider atau data menghasilkan 503 dan transaksi dibatalkan.
- Workflow `.github/workflows/daily-update.yml` meminta pembaruan pukul 23.00 UTC (06.00 WIB hari berikutnya). Agar jadwal aktif, pasang workflow di default branch, deploy backend, isi GitHub Secrets `BACKEND_URL` (HTTPS) dan `SCHEDULER_SECRET`, serta set secret yang sama di backend.
- Jalankan `python -m pytest backend/tests -q` dengan konfigurasi PYTHONPATH proyek. Tes lokal memakai SQLite dan memeriksa paritas lima kota serta pengulangan scheduler tanpa duplikasi.

---

## 4. Frontend Dashboard (Alif)
- Dibangun dengan **React + TypeScript + Vite + Tailwind CSS + Recharts** (`frontend/`).
- **Fitur Utama:** Pemilih 5 kota (WIB/WITA), kartu **Ringkasan Cuaca Hari Ini**, kartu sorotan besok (`t+1`), kartu prakiraan ML `1–3 hari`, 4 grafik interaktif Recharts (Suhu, Curah Hujan, Kelembapan, dan *Actual vs Predicted*), toggle satuan `°C / °F`, loading skeleton ramah *cold start*, *empty/error state*, dan mode demo (`VITE_USE_MOCK`).
- **Screenshot Dashboard:** *(Alif: tambahkan screenshot tampilan desktop & mobile di sini setelah terhubung ke backend production.)*

---

## 5. Cara Menjalankan Project (Lokal)

### Prasyarat
- Python 3.12 (`uv` atau `venv`) dan Node.js 18+

### A. Setup Python Environment & Tes ML (macOS / Linux)
```bash
uv venv --python 3.12
source .venv/bin/activate
uv pip install -r backend/requirements.txt

# Verifikasi fitur, inference ML, dan backfill 14 hari
python -m ml.src.features
python -m ml.src.inference
python -m ml.src.export_backfill
```

### B. Menjalankan Backend FastAPI & Test Suite
Salin `backend/.env.example` menjadi `backend/.env` lalu isi `DATABASE_URL` & `SCHEDULER_SECRET`.

**macOS / Linux:**
```bash
PYTHONPATH=backend:. pytest backend/tests -q -p no:cacheprovider
PYTHONPATH=backend:. uvicorn app.main:app --reload
```

**Windows (PowerShell):**
```powershell
$env:PYTHONPATH = "backend;."
.\.venv\Scripts\python.exe -m pytest backend/tests -q -p no:cacheprovider
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```
Buka Swagger UI di `http://127.0.0.1:8000/docs`.

### C. Menjalankan Frontend
```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```
Buka dashboard di `http://localhost:5173`. Set `VITE_USE_MOCK=false` dan `VITE_API_BASE_URL=http://127.0.0.1:8000` untuk terhubung ke backend lokal.

---

## 6. Lessons Learned & Future Work

### Lessons Learned
1. **Model sederhana yang ter-regularisasi sering mengalahkan model kompleks:** Pada data cuaca harian 5 tahun (~7.200 baris train), `Ridge` & `LogisticRegression` mengalahkan `RandomForest`, `LightGBM`, dan `XGBoost` di `TimeSeriesSplit` CV sekaligus menghasilkan artefak hanya **16 KB**.
2. **Transformasi target berbasis EDA berdampak besar:** Mengetahui distribusi hujan yang *zero-inflated* & *right-skewed* di EDA menuntun kita ke **Two-Stage + `log1p`**, yang memangkas MAE curah hujan hingga ~15% di bawah baseline.
3. **Waspada evaluasi sirkular pada API cuaca:** `historical-forecast-api` Open-Meteo (day-0) ternyata identik dengan Archive API (`MAE = 0.0`); evaluasi yang jujur mewajibkan **Previous Model Runs API (`_previous_day1..3`)**.
4. **Kontrak tertulis sejak Hari 1 mencegah *training-serving skew*:** Membagi `ml/src/features.py` & `ml/src/inference.py` dalam monorepo serta menyamakan timezone (`Asia/Makassar` WITA) membuat 15 tes paritas Notebook vs API langsung lulus 100%.

### Future Work (Di Luar Cakupan 3 Minggu)
- Eksperimen model sekuensial (LSTM/Prophet/ARIMA) dan prakiraan per jam (*hourly*).
- Penambahan cuaca *live* per 15 menit (`current=`) dan variabel atmosfer tambahan (arah angin, CAPE, citra satelit).
- Retraining terjadwal otomatis (tiap 6–12 bulan untuk mitigasi *climate/concept drift*) serta peta cuaca interaktif.