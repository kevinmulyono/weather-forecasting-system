# Model Input/Output Specification (`docs/model_io.md`)

Dokumen ini adalah kontrak teknis antara **ML (Kevin)**, **Backend Data (Izzan)**, **Backend ML Serving (Arkan)**, dan **Frontend (Alif)**.  
Setiap perubahan pada kolom, satuan, atau format JSON wajib didiskusikan terlebih dahulu di grup tim.

---

## 1. Daftar Kota Final & Timezone

Koordinat dan timezone berikut **wajib identik** saat penarikan data training (Archive API) maupun inference (Forecast API).

| City | Latitude | Longitude | Timezone |
| :--- | :---: | :---: | :--- |
| Jakarta | -6.2088 | 106.8456 | `Asia/Jakarta` |
| Bandung | -6.9175 | 107.6191 | `Asia/Jakarta` |
| Surabaya | -7.2575 | 112.7521 | `Asia/Jakarta` |
| Medan | 3.5952 | 98.6722 | `Asia/Jakarta` |
| Makassar | -5.1477 | 119.4327 | `Asia/Makassar` |

---

## 2. Sumber Data & Variabel Open-Meteo

- **Training (Kevin)**: `https://archive-api.open-meteo.com/v1/archive` (5 tahun historis)
- **Inference (Izzan)**: `https://api.open-meteo.com/v1/forecast` (parameter `past_days=14`, `forecast_days=1`)

Variabel harian (`daily`) yang digunakan — **nama kolom & satuan wajib sama**:

| Nama Variabel Open-Meteo | Satuan | Deskripsi |
| :--- | :---: | :--- |
| `time` (diubah menjadi `date`) | `YYYY-MM-DD` | Tanggal lokal sesuai timezone kota |
| `temperature_2m_mean` | `°C` | Suhu rata-rata harian |
| `temperature_2m_max` | `°C` | Suhu maksimum harian |
| `temperature_2m_min` | `°C` | Suhu minimum harian |
| `precipitation_sum` | `mm` | Total curah hujan harian |
| `relative_humidity_2m_mean` | `%` | Kelembapan rata-rata harian |
| `wind_speed_10m_max` | `km/h` | Kecepatan angin maksimum harian |
| `surface_pressure_mean` | `hPa` | Tekanan permukaan rata-rata harian |

---

## 3. Kontrak Input: `get_recent_weather(city)` (Izzan → Arkan → Model)

Fungsi `get_recent_weather(city)` milik Izzan harus mengembalikan data cuaca harian terbaru dalam bentuk `list[dict]` atau `pandas.DataFrame` dengan syarat:
- **Jumlah hari minimum**: **14 hari terakhir** (dibutuhkan untuk menghitung `lag_7` dan `rolling_7` tanpa `NaN`, dengan buffer jika ada data kosong).
- **Urutan**: Kronologis menaik (`date` terlama → terbaru).
- **Kolom wajib**: `date`, `temperature_2m_mean`, `temperature_2m_max`, `temperature_2m_min`, `precipitation_sum`, `relative_humidity_2m_mean`, `wind_speed_10m_max`, `surface_pressure_mean`.

### Contoh Input (`recent_df` / list of dict)
```json
[
  {
    "date": "2026-11-29",
    "temperature_2m_mean": 27.3,
    "temperature_2m_max": 32.2,
    "temperature_2m_min": 24.6,
    "precipitation_sum": 8.0,
    "relative_humidity_2m_mean": 86,
    "wind_speed_10m_max": 7.7,
    "surface_pressure_mean": 1011.3
  },
  {
    "date": "2026-11-30",
    "temperature_2m_mean": 27.9,
    "temperature_2m_max": 31.7,
    "temperature_2m_min": 25.0,
    "precipitation_sum": 5.1,
    "relative_humidity_2m_mean": 84,
    "wind_speed_10m_max": 7.8,
    "surface_pressure_mean": 1010.7
  }
]
```

---

## 4. Arsitektur Fitur & Target Model (Internal `ml/src/`)

Arkan **tidak perlu** menghitung fitur manual — semua feature engineering dilakukan di dalam modul bersama `ml/src/features.py` yang dipanggil oleh `ml/src/inference.py`.

- **Fitur yang dihasilkan `features.py`**:
  - Lag: `1, 2, 3, 7` hari untuk variabel cuaca utama
  - Rolling window (hanya data hingga hari ini, tanpa leakage): rata-rata / total `3` dan `7` hari
  - Fitur kalender: `month`, `dayofyear_sin`, `dayofyear_cos`
  - Fitur lokasi: `latitude`, `longitude` (dan/atau city encoding)
- **Strategi Horizon**: Direct forecasting (`t+1`, `t+2`, `t+3` hari ke depan).
- **Target Prediksi (Opsi A — Semua diprediksi ML)**:
  - `temperature`: regresi `temperature_2m_mean` (°C)
  - `humidity`: regresi `relative_humidity_2m_mean` (%)
  - `wind_speed`: regresi `wind_speed_10m_max` (km/h)
  - `rain_probability` & `precipitation_mm`: **Two-Stage Model**
    - **Definisi hari hujan**: `precipitation_sum >= 1.0 mm`
    - Stage 1 (Classifier): memprediksi `rain_probability` (`0.0` – `1.0`)
    - Stage 2 (Regressor): dilatih khusus pada hari hujan (`>= 1.0 mm`). Jika `rain_probability < 0.5`, maka `precipitation_mm` diset `0.0`.

---

## 5. Aturan `weather_condition` (Untuk Arkan & Alif)

Nilai `weather_condition` hanya terdiri dari **4 kategori** berikut (dihitung otomatis oleh `ml/src/inference.py`):

| Kondisi | Aturan |
| :--- | :--- |
| `"Heavy Rain"` | `rain_probability >= 0.50` dan `precipitation_mm >= 20.0` |
| `"Rainy"` | `rain_probability >= 0.50` dan `precipitation_mm < 20.0` |
| `"Cloudy"` | `0.25 <= rain_probability < 0.50` |
| `"Clear"` | `rain_probability < 0.25` |

---

## 6. Kontrak Fungsi Inference & Output JSON

Arkan cukup meng-import langsung dari monorepo:
```python
from ml.src.inference import predict

result = predict(recent_df=df, city="Jakarta", days=3)
```

### Contoh Output JSON (Sesuai Kontrak Tim)
```json
{
  "location": {
    "city": "Jakarta",
    "latitude": -6.2088,
    "longitude": 106.8456
  },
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
  "model_info": {
    "name": "LogisticRegression + Ridge",
    "version": "1.1"
  }
}
```

---

## 7. Catatan Penting Deployment (Arkan & Izzan)
- Versi `scikit-learn`, `lightgbm`, `xgboost`, `pandas`, `numpy`, dan `joblib` di environment backend **harus sama** dengan yang sudah dikunci di `ml/requirements.txt`.
- File model final disimpan di `ml/models/weather_model.joblib` (ukuran aktual **16 KB**, jauh di bawah batas 20–50 MB di PRD v0.2) agar aman di RAM free tier dan *cold start* tetap cepat.
- **Ketahanan input & fallback (`ml/src/inference.py`)**: otomatis mengonversi tipe `Decimal`/`str` ke numerik, mendeteksi & menambal tanggal bolong (*date gap*) dengan *warning* di log, serta melakukan *fallback* aman ke hari lengkap sebelumnya jika baris hari berjalan (`forecast_days=1`) mengandung `null`.