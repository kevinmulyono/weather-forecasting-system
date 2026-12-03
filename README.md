# weather-forecasting-system

## Menjalankan API Model v1

Dari root monorepo di PowerShell dengan Python dalam virtual environment proyek:

```powershell
$env:PYTHONPATH = 'backend'
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m ml.src.inference
.\.venv\Scripts\python.exe -m pytest backend/tests -q -p no:cacheprovider
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

FastAPI memuat bundle Kevin saat startup. GET /health membaca status bundle dari modul inference. Swagger tersedia di http://127.0.0.1:8000/docs.

GET /forecast?city=Makassar&days=2 memerlukan fungsi sinkron get_recent_weather(city) yang dipasang pada app.state.get_recent_weather. Fungsi menerima nama kota baku dan mengembalikan setidaknya 14 hari data sesuai docs/model_io.md. Endpoint mengirim data tersebut ke predict() dan memvalidasi hasil dengan ForecastResponse. Jika penyedia data belum terpasang, endpoint mengembalikan HTTP 503. Tes menggunakan riwayat dari CSV proyek.

POST /internal/update masih menjalankan simulasi minggu pertama untuk lima kota. Header X-Scheduler-Secret harus cocok dengan SCHEDULER_SECRET. Penjadwalan harian dan penyimpanan PostgreSQL menunggu integrasi backend.
