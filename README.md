# weather-forecasting-system

## Model serving (Arkan, minggu 1)

`GET /forecast?city=Makassar&days=2` menghasilkan dua prakiraan dummy mulai besok menurut tanggal lokal Makassar (WITA). Jakarta, Bandung, Surabaya, dan Medan memakai WIB. Nama kota mengabaikan kapitalisasi. Parameter `days` menerima 1–3 dan bernilai 3 jika dilewati. Respons berisi `location`, `forecast`, dan `model_info`. Nama model minggu pertama adalah `DummyBaseline`.

Jalankan dari root proyek di PowerShell dengan virtual environment `.venv` yang sudah tersedia.

```powershell
cd backend
..\.venv\Scripts\python.exe -m pip install -r requirements.txt
..\.venv\Scripts\python.exe -m pytest tests -q -p no:cacheprovider
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Buka Swagger di `http://127.0.0.1:8000/docs`. Hasil pengujian lokal minggu 1 adalah 7 tes lulus, mencakup startup, struktur JSON, lima kota, validasi parameter, klasifikasi kondisi cuaca, dan autentikasi endpoint internal.

`POST /internal/update` menghitung dummy untuk lima kota dan memerlukan header `X-Scheduler-Secret` yang cocok dengan variabel lingkungan `SCHEDULER_SECRET`. Penjadwalan harian dan penyimpanan hasil menunggu integrasi backend. Setelah serah terima, Arkan akan menghubungkan `get_recent_weather(city)` dari Izzan ke `ml.src.inference.predict(recent_df, city, days)` dari Kevin dan menguji kesamaan hasil API dengan keluaran model.
