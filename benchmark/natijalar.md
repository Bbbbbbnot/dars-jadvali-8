### GET /api/toqnashuvlar — butun jadvalni tekshirish

| Ko‘rsatkich | Monolit | Monolit + mikroservis | Farq |
|---|---:|---:|---:|
| O‘rtacha javob vaqti, ms | 2.75 | 4.84 | +76% |
| Median (p50), ms | 2.64 | 4.74 | +80% |
| p95, ms | 3.33 | 5.65 | +70% |
| Maksimal, ms | 5.33 | 8.92 | +67% |
| O‘tkazuvchanlik, so‘rov/s (10 parallel) | 211.8 | 159.0 | -25% |
| Xatolar | 0 | 0 | — |
| Xotira (RSS), MB | 67.5 | 106.6 | +58% |
| CPU vaqti, s | 2.97 | 4.61 | +55% |
| Jarayonlar soni | 1 | 2 | +100% |

### POST /api/darslar/tekshirish — bitta darsni tekshirish

| Ko‘rsatkich | Monolit | Monolit + mikroservis | Farq |
|---|---:|---:|---:|
| O‘rtacha javob vaqti, ms | 5.56 | 8.37 | +51% |
| Median (p50), ms | 4.78 | 8.16 | +71% |
| p95, ms | 9.78 | 10.67 | +9% |
| Maksimal, ms | 23.52 | 13.6 | -42% |
| O‘tkazuvchanlik, so‘rov/s (10 parallel) | 122.7 | 136.9 | +12% |
| Xatolar | 0 | 0 | — |
| Xotira (RSS), MB | 67.7 | 106.3 | +57% |
| CPU vaqti, s | 4.64 | 6.01 | +30% |
| Jarayonlar soni | 1 | 2 | +100% |

Mikroservisga to‘g‘ridan-to‘g‘ri so‘rov (scan, 22 ta dars): o‘rtacha 2.2 ms, p95 3.04 ms.

Sharoit: 300 ta so‘rov, Python 3.12.8, win32, 8 CPU.
