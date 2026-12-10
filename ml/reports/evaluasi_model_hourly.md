# Laporan Evaluasi Model 3-Jam (`v2.0`) — Weather Forecasting System (Indonesia)

## 1. Ringkasan Eksekutif
Model prakiraan cuaca **per 3 jam (`v2.0`)** dilatih secara independen dari model harian (`v1.1`) menggunakan pendekatan **Global Multi-Horizon** (1 set model global dengan input `horizon_hours = 27..96` jam dari *cutoff* tetap `H-1 21:00` lokal).

- **Model Terpilih (Otomatis via CV):** `Hybrid 3-Hourly Global (HistGB + LightGBM)` (`v2.0`)
- **Ukuran Artifak:** `ml/models/weather_model_hourly.joblib` = **1.24 MB** (memenuhi syarat PRD `< 10 MB`)
- **Dataset:** 3 tahun historis *hourly* Open-Meteo Archive (`2023-12-04` s.d. `2026-12-04`), **131.640 baris mentah** → **131.040 baris multi-horizon** (5 kota × 1.093 tanggal *cutoff* × 24 horizon), 0 missing, 0 duplikat, 0 gap jam.
- **Validasi Anti-Leakage:** Split kronologis 80/20 dengan **embargo 4 hari** di antara Train dan Test, serta `TimeSeriesSplit` 4-fold **berbasis grup tanggal `cutoff_date` unik** agar 24 horizon dari hari yang sama tidak pernah terbelah antar fold.

---

## 2. Perbandingan Model vs Baseline Diurnal Climatology (Test Set Kronologis)

Test set mencakup ~7 bulan terakhir masa depan (**26.160 baris**). Baseline adalah **Diurnal Climatology** (rata-rata historis per kombinasi `kota × jam target × bulan` yang di-fit murni di data train). *Catatan: MAPE tidak digunakan untuk curah hujan karena distribusinya zero-inflated.*

| Target | Model Terbaik (CV) | CV Score | Test MAE / PR-AUC | Test RMSE / F1 | Baseline | Kalahkan Baseline? |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **Temperature (°C)** | `HistGB` | 0.9379 | **1.0325 °C** | 1.3250 °C | 1.3263 °C | **Ya (-22.2% MAE)** |
| **Cloud Cover (%)** | `LightGBM` | 18.9323 | **26.6657 %** | 32.9604 % | 27.4350 % | **Ya (-2.8% MAE)** |
| **Rain Probability (`>= 0.2 mm/3j`)** | `HistGB` | 0.6224 | **PR-AUC 0.6575** | F1 0.5471 (Brier 0.1430) | PR-AUC 0.6559 | **Ya** |
| **Precipitation (mm/3j, Two-Stage `log1p`)** | `HistGB_Log1p` | 0.9901 | **0.5467 mm** | 1.5347 mm | 0.7805 mm | **Ya (-30.0% MAE)** |

### Mengapa Tree/GBDT Menang di `v2.0` (Berbeda dengan Linear/Ridge di `v1.1`)?
Pada resolusi harian (`v1.1`), hubungan cuaca antar hari cenderung halus dan linear sehingga `Ridge`/`LogisticRegression` unggul. Sebaliknya, pada resolusi **3-jam (`v2.0`)**, terdapat interaksi **non-linear** yang kuat antara *jam target (pagi/siang/sore/malam) × kota × kelembapan/awan terakhir*, sehingga model berbasis *Gradient Boosted Trees* (`HistGradientBoosting` + `LightGBM`) mampu memotong error suhu dari `1.20 °C` (Ridge) menjadi `1.03 °C` dan meningkatkan F1 hujan dari `0.477` (LogReg) menjadi `0.547`.

---

## 3. Evaluasi Test Set per Kota (Model Final)

| Kota | Temp MAE (°C) | Cloud MAE (%) | Rain PR-AUC | Rain F1 | Precip MAE (mm/3j) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Jakarta** | 1.310 | 28.10 | 0.640 | 0.536 | 0.432 |
| **Bandung** | 1.215 | 28.63 | 0.571 | 0.518 | 0.347 |
| **Surabaya** | 0.894 | 31.62 | 0.366 | 0.242 | 0.185 |
| **Medan** | 0.884 | 12.05 | 0.779 | 0.628 | 1.541 |
| **Makassar** | 0.859 | 32.94 | 0.660 | 0.557 | 0.228 |

*Catatan meteorologis:* Surabaya memiliki `Rain PR-AUC` lebih rendah namun `Precip MAE` sangat kecil (`0.185 mm`) karena periode test set jatuh di musim kemarau panjang dengan frekuensi hujan rendah. Sebaliknya, Medan memiliki curah hujan konsisten sepanjang tahun sehingga `Rain PR-AUC` mencapai `0.779`.

---

## 4. Visualisasi Pendukung
- Pola diurnal historis 5 kota: [`07_diurnal_patterns_5cities.png`](figures/07_diurnal_patterns_5cities.png)
- Evaluasi Test Set per jam (Model Final vs Baseline): [`08_hourly_eval_vs_baseline.png`](figures/08_hourly_eval_vs_baseline.png)

---

## 5. Keterbatasan & Transparansi
1. **Independensi dari Model Harian (`v1.1`):** Prediksi 3-jam dihasilkan oleh model diurnal terpisah untuk memetakan jam rawan hujan lokal; perbedaan ringan terhadap ringkasan harian `v1.1` adalah hal yang wajar secara statistik dan dijelaskan transparan di UI.
2. **Hujan Konvektif Lokal:** Prediksi curah hujan 3-jam ekstrem (badai singkat) tetap memiliki variansi tinggi pada horizon `H+2` hingga `H+3` karena hanya menggunakan fitur historis permukaan tanpa asimilasi radar/satelit real-time (kebutuhan *real-time* dilayani terpisah oleh peta radar RainViewer).