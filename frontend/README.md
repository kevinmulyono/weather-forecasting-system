# Weather Forecast – Frontend

Dashboard prakiraan cuaca (React + TypeScript + Vite + Tailwind + Recharts) yang menampilkan output model ML sesuai **kontrak data** tim. Desainnya mengikuti file Penpot "Weather Forecast" (tema gelap, kartu kaca, aksen oranye).

## Menjalankan

```bash
npm install
cp .env.example .env   # VITE_USE_MOCK=true → pakai data contoh
npm run dev            # http://localhost:5173
```

Untuk memakai backend asli, isi `.env`:

```
VITE_API_BASE_URL=https://<backend>.onrender.com
VITE_USE_MOCK=false
```

Frontend memanggil `GET {VITE_API_BASE_URL}/forecast?city=Jakarta&days=3`.

## Kontrak data yang dibaca

```json
{
  "location": { "city": "Jakarta", "latitude": -6.2088, "longitude": 106.8456 },
  "forecast": [
    { "date": "2026-12-03", "temperature": 28.7, "rain_probability": 0.65,
      "precipitation_mm": 6.4, "humidity": 82, "wind_speed": 12.0, "weather_condition": "Rainy" }
  ],
  "model_info": { "name": "DummyBaseline", "version": "0.1" }
}
```

Satuan: suhu °C, hujan mm, kelembapan %, angin km/h, `rain_probability` 0–1, tanggal `YYYY-MM-DD`.
Tipe TypeScript-nya ada di `src/types/forecast.ts`, dan response divalidasi di `src/lib/api.ts` sebelum ditampilkan.

## Pemetaan data → UI

| Field | Ditampilkan di |
|---|---|
| `location.city`, koordinat | Header, panel Info Model |
| `forecast[0]` | Kartu utama (suhu besar, kondisi, peluang hujan) + Rincian Prakiraan |
| `forecast[]` | Kartu per hari, grafik suhu, curah hujan (+ peluang hujan), kelembapan |
| `weather_condition` | Label Bahasa Indonesia + ikon (`src/lib/weather.ts`) |
| `model_info` | Badge di header, kartu utama, panel Info Model |

Jumlah hari mengikuti panjang array `forecast` (1–3 hari). Kalau model mengirim lebih sedikit dari yang diminta, ada catatan kecil di bawah daftar prakiraan.

`weather_condition` yang dikenal: `Sunny`, `Clear`, `Partly Cloudy`, `Cloudy`, `Overcast`, `Rainy`, `Rain`, `Stormy`, `Thunderstorm`. Nilai lain tetap tampil apa adanya dengan ikon awan.

## State

- **Loading**: skeleton saat request berjalan
- **Empty / not found**: kota tidak tersedia (404) atau `forecast` kosong
- **Error**: network/timeout (10 detik), error server, atau format response di luar kontrak; ada tombol "Coba lagi"

## Struktur

```
src/
  types/forecast.ts        tipe kontrak data
  data/mockForecast.ts     contoh output model
  lib/api.ts               fetch + validasi + mode mock
  lib/cities.ts            daftar kota & horizon
  lib/format.ts            format tanggal/angka (id-ID)
  lib/weather.ts           kondisi cuaca → label & ikon
  hooks/useForecast.ts     state loading/success/empty/error
  components/              Header, Sidebar, HeroCard, ConditionsCard,
                           ForecastList, CityList, ModelInfoCard, States,
                           charts/ForecastCharts
```

## Deploy (Vercel)

Framework preset **Vite**, build command `npm run build`, output `dist`. Isi `VITE_API_BASE_URL` dan `VITE_USE_MOCK=false` di Environment Variables. Pastikan backend mengizinkan domain Vercel lewat CORS.
