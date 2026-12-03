# Laporan Evaluasi Model — Weather Forecasting System

**Penulis:** Kevin (Project Lead, Data Analyst & Data Scientist)  
**Model Final:** `LogisticRegression + Ridge` (`version: 1.1`, `ml/models/weather_model.joblib`, ukuran **16 KB**)  
**Periode Dataset:** `2021-11-25` s.d. `2026-11-25` (5 tahun penuh, 5 kota Indonesia, 9.135 baris, 0 missing values)  
**Skema Evaluasi:** *Chronological Split* ketat — Train 4 tahun (`< 2025-11-26`, `target_date < 2025-11-26`), Test 1 tahun penuh (`2025-11-26` s.d. `2026-11-25`), *TimeSeriesSplit* 5-fold CV untuk seleksi & tuning model.

---

## 1. Arsitektur & Keputusan Ilmiah

1. **Direct Multi-Horizon Global Model**: 15 sub-model (5 target × 3 horizon `t+1, t+2, t+3`) lintas 5 kota menggunakan 52 fitur kausal dari `ml/src/features.py` (lag 1/2/3/7 hari, rolling mean/std/sum 3 & 7 hari, fitur kalender `sin/cos`, koordinat, dan one-hot 5 kota deterministik).
2. **Opsi A (Full ML)**: Seluruh target numerik di kontrak JSON (`temperature`, `humidity`, `wind_speed`, `rain_probability`, `precipitation_mm`) diprediksi oleh model ML sendiri.
3. **Two-Stage Rain Model (`>= 1.0 mm`)**:
   - **Stage 1 (Classifier)**: memprediksi `rain_probability` (`LogisticRegression` ter-regularisasi).
   - **Stage 2 (Regressor)**: dilatih khusus pada hari hujan (`>= 1.0 mm`) dengan **transformasi target `log1p`/`expm1`** (`Ridge_Log1p`) untuk menangani distribusi curah hujan yang *zero-inflated* & *right-skewed*. Jika `rain_probability < 0.50`, `precipitation_mm` otomatis `0.0`.
   - Evaluasi hujan memakai **F1, PR-AUC, Brier Score** (klasifikasi) dan **MAE, RMSE** (regresi — **tanpa MAPE**).

---

## 2. Perbandingan Model vs Baseline (Test Set 1 Tahun)

### A. Eksperimen Awal (v1.0) vs Model Tuned Final (v1.1) — Semua Target Mengalahkan Baseline

| Target | Horizon | Baseline Terbaik | Linear/LogReg (v1.0) | Random Forest | LightGBM (Tuned) | **Model Final v1.1** |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Suhu (°C) MAE** | `t+1` | 0.494 (Pers) | 0.469 | 0.483 | 0.483 | **0.469** (`Ridge`) |
| **Suhu (°C) MAE** | `t+2` | 0.636 (Pers) | 0.580 | 0.601 | 0.593 | **0.582** (`Ridge`) |
| **Suhu (°C) MAE** | `t+3` | 0.702 (Pers) | 0.631 | 0.655 | 0.641 | **0.632** (`Ridge`) |
| **Kelembapan (%) MAE** | `t+1 / t+2 / t+3` | 3.29 / 4.37 / 4.95 | 3.13 / 4.02 / 4.44 | 3.23 / 4.27 / 4.74 | 3.26 / 4.30 / 4.74 | **3.13 / 4.03 / 4.44** (`Ridge`) |
| **Angin (km/h) MAE** | `t+1 / t+2 / t+3` | 2.08 / 2.07 / 2.07 | 1.81 / 1.94 / 1.99 | 1.87 / 2.05 / 2.13 | 1.82 / 1.96 / 2.03 | **1.81 / 1.94 / 1.99** (`Ridge`) |
| **Hujan Klasifikasi F1** | `t+1 / t+2 / t+3` | 0.855 / 0.856 / 0.857 | 0.877 / 0.867 / 0.863 | 0.877 / 0.863 / 0.854 | 0.876 / 0.861 / 0.858 | **0.877 / 0.866 / 0.865** (`LogReg`) |
| **Hujan Klasifikasi PR-AUC** | `t+1 / t+2 / t+3` | 0.893 (Clim) | 0.923 / 0.893 / 0.891 | 0.916 / 0.896 / 0.892 | 0.917 / 0.896 / 0.896 | **0.924 / 0.897 / 0.899** (`LogReg`) |
| **Hujan (mm) MAE** | `t+1 / t+2 / t+3` | 4.89 / 5.24 / 5.23 | 4.54 / 4.84 / 4.93 | 4.73 / 4.99 / 5.19 | 4.83 / 5.12 / 5.37 | **4.15 / 4.38 / 4.45** (`Ridge_Log1p`) |
| **Hujan (mm) RMSE** | `t+1 / t+2 / t+3` | 7.60 / 7.27 / 7.27 | 7.10 / 7.26 / 7.33 | 7.25 / 7.40 / 7.56 | 7.42 / 7.69 / 7.91 | **7.11 / 7.18 / 7.19** (`Ridge_Log1p`) |

*(Catatan: angka LightGBM pada baris Hujan mm berasal dari eksperimen v1.0; versi tuned pada `t+3` mencapai MAE `5.14 mm`.)*
Catatan: angka LightGBM pada baris Hujan mm berasal dari eksperimen v1.0; versi tuned pada t+3 mencapai MAE 5.14 mm.
**Temuan Kunci Pemilihan Model:**
- Model linear ter-regularisasi (`Ridge` & `LogisticRegression`) secara konsisten mengalahkan model berbasis pohon pada `TimeSeriesSplit` CV karena deret waktu cuaca harian dengan fitur lag + rolling + siklis bersifat sangat *autoregressive* linear, sementara pohon pada ~7.200 baris train cenderung overfitting terhadap noise harian.
- Transformasi **`log1p` pada Stage 2 curah hujan** menurunkan MAE secara signifikan (**~8–10% lebih rendah dari v1.0** dan **~15% lebih rendah dari baseline**) sekaligus membuat RMSE mengalahkan baseline di seluruh horizon.
- Ukuran bundle final hanya **16 KB** (jauh di bawah batas 20–50 MB di PRD v0.2), menjamin *cold start* cepat di server free tier.

---

## 3. Perbandingan dengan Open-Meteo Forecast (Previous Model Runs API)

> **Catatan Metodologi:** Evaluasi awal terhadap `historical-forecast-api` (day-0) menghasilkan selisih `0.0` terhadap Archive API karena keduanya bersumber dari model analisis yang sama. Oleh karena itu, perbandingan jujur dilakukan menggunakan **Open-Meteo Previous Model Runs API** (`_previous_day1`, `_previous_day2`, `_previous_day3`) — yaitu prakiraan NWP aktual yang diterbitkan 1, 2, dan 3 hari sebelumnya pada periode uji 1 tahun penuh (`1.810–1.820` sampel per horizon).

![Perbandingan Model vs Open-Meteo](figures/05_model_vs_openmeteo.png)

| Target | Horizon | Persistence | **Model ML v1.1** | Open-Meteo Forecast (NWP) |
| :--- | :---: | :---: | :---: | :---: |
| **Suhu (°C) MAE / RMSE** | `t+1` | 0.494 / 0.648 | **0.469 / 0.601** | 0.465 / 0.614 |
| **Suhu (°C) MAE / RMSE** | `t+2` | 0.636 / 0.826 | **0.582 / 0.743** | 0.561 / 0.744 |
| **Suhu (°C) MAE / RMSE** | `t+3` | 0.702 / 0.919 | **0.632 / 0.807** | 0.619 / 0.819 |
| **Kelembapan (%) MAE** | `t+1 / t+3` | 3.29 / 4.95 | 3.13 / 4.44 | **2.85 / 4.13** |
| **Angin (km/h) MAE / RMSE** | `t+1` | 2.102 / 2.722 | **1.812 / 2.314** | 1.795 / 2.330 |
| **Angin (km/h) MAE / RMSE** | `t+3` | 2.496 / 3.221 | **1.993 / 2.600** | 2.028 / 2.611 |
| **Hujan (mm) MAE / RMSE** | `t+1` | 4.891 / 8.660 | 4.145 / 7.107 | **3.795 / 7.060** |
| **Hujan (mm) MAE / RMSE** | `t+3` | 5.598 / 9.741 | **4.451 / 7.192** | 4.378 / 7.500 |
| **Klasifikasi Hujan F1** | `t+1 / t+2 / t+3` | 0.849 / 0.818 / 0.809 | 0.877 / 0.866 / 0.865 | **0.894 / 0.888 / 0.873** |

**Analisis:**
- **Mengapa Open-Meteo unggul di kelembapan & hujan `t+1`?** Open-Meteo menjalankan model fisika atmosfer 3D global (ECMWF/GFS) dengan asimilasi satelit dan radar, sedangkan model kita hanya memakai data permukaan 1 titik per kota.
- **Keunggulan tak terduga Model ML v1.1:** Pada **RMSE suhu (`t+1..t+3`)**, **angin (`t+3`)**, dan **RMSE hujan (`t+3`)**, model ML v1.1 justru **mengalahkan Open-Meteo** karena regularisasi meredam prediksi ekstrem yang sering memicu error besar pada lead time 2–3 hari.

---

## 4. Analisis Error (per Kota & per Bulan) serta Kalibrasi Probabilitas

![Analisis Error dan Kalibrasi](figures/06_error_analysis_and_calibration.png)

### A. Performa per Kota (`t+1`)
| Kota | Suhu MAE (°C) | Suhu RMSE (°C) | Hujan MAE (mm) | Hujan RMSE (mm) | Hujan F1 |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Surabaya** | **0.432** | 0.576 | **2.531** | **4.298** | 0.853 |
| **Makassar** | 0.442 | 0.563 | 4.012 | 7.474 | 0.855 |
| **Bandung** | 0.457 | **0.560** | 2.991 | 4.718 | 0.807 |
| **Medan** | 0.501 | 0.651 | 6.832 | 10.143 | **0.959** |
| **Jakarta** | 0.511 | 0.649 | 4.358 | 7.287 | 0.861 |

- **Medan** memiliki `precip_MAE` tertinggi (`6.83 mm`) karena curah hujan rata-ratanya 2× kota lain (tipe iklim ekuatorial, hujan ~91% hari dengan badai >100 mm), namun **F1 hujannya tertinggi (`0.959`)**.
- **Bandung** memiliki F1 hujan terendah (`0.807`) karena sifat hujan lokal pegunungan (*orografis*) di dataran tinggi yang lebih sulit ditangkap dari data permukaan.
- **Jakarta** memiliki error suhu tertinggi (`0.511 °C` di `t+1`, `0.719 °C` di `t+3`) akibat kombinasi efek urban dan awan hujan konvektif mendadak.

### B. Performa per Bulan (`t+1`)
- **Puncak Musim Hujan (Des–Feb)**: `precip_MAE` paling tinggi (**5.98–7.08 mm**) karena lonjakan hujan lebat harian, namun `rain_F1` sangat tinggi (**0.953–0.956**).
- **Musim Kemarau (Jul–Agt)**: error suhu (**0.31–0.35 °C**) dan jumlah hujan (**1.23–1.35 mm**) paling rendah, namun `rain_F1` turun (**0.644–0.744**) karena hujan menjadi kejadian langka/acak (*rare event*).
- **Pancaroba (Mar–Apr)**: error suhu sedikit naik (**0.56–0.57 °C**) akibat transisi angin monsun.

### C. Kalibrasi Probabilitas Hujan
- **Brier Score**: `0.122` (`t+1`), `0.132` (`t+2`), `0.136` (`t+3`).
- Kurva kalibrasi pada grafik di atas menempel sangat dekat dengan garis diagonal ideal — artinya angka `rain_probability` yang ditampilkan ke pengguna di dashboard **terkalibrasi dengan baik dan dapat dipercaya**.

---

## 5. Limitasi Teknis & Future Work
- Model hanya memakai data cuaca permukaan (*single-point*), belum memanfaatkan citra satelit/radar atau variabel arah angin & *convective available potential energy* (CAPE).
- Baris hari berjalan (`forecast_days=1`) dari Open-Meteo Forecast API saat inference merupakan estimasi agregat harian (bukan observasi final 24 jam seperti Archive API); `ml/src/inference.py` sudah menyertakan fallback aman jika ada nilai `null` atau tanggal bolong.