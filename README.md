# Universitet dars jadvali tizimi (8-variant)

**Hisobot (Word):** [docs/HISOBOT.docx](docs/HISOBOT.docx) · [Markdown](docs/HISOBOT.md)

**Bulutdagi demo:** https://jadval-monolith.onrender.com (Render.com, bepul tarif — birinchi ochilish ~50 s)

Bulutli hisoblash fanidan 3 ta mustaqil ish uchun loyiha. Modernizatsiya qilingan modul — **jadval to‘qnashuvlarini tekshirish**.

| Papka | Tarkibi |
|---|---|
| `monolith/` | Flask monolit ilova: fanlar, o‘qituvchilar, auditoriyalar, darslar (CRUD, qidiruv), haftalik jadval, to‘qnashuvlarni tekshirish, REST API |
| `conflict-service/` | Ajratilgan **to‘qnashuv tekshirish mikroservisi** + AWS Lambda (serverless) varianti |
| `docker-compose.yml` | PostgreSQL + mikroservis + monolit |
| `.github/workflows/ci-cd.yml` | GitHub Actions: lint → test → Docker build/push → integratsion test → deploy |
| `render.yaml` | Render.com (PaaS) blueprint |
| `benchmark/` | Monolit va mikroservis variantlarini taqqoslash skripti va natijalari |
| `docs/HISOBOT.md` | To‘liq hisobot (sxemalar, skrinshotlar, natijalar, xulosa) |

## 1. Lokal ishga tushirish (Docker’siz)

```powershell
cd monolith
python -m pip install -r requirements.txt -r requirements-dev.txt
copy .env.example .env
python app.py
```
Brauzerda: http://127.0.0.1:5000 (birinchi ishga tushishda demo jadval qo‘shiladi: 6 fan, 5 o‘qituvchi, 5 auditoriya, 3 guruh, 22 dars).

Mikroservis rejimi (3-MT):
```powershell
cd conflict-service
python -m pip install -r requirements.txt waitress
$env:CONFLICT_API_KEY="dev-kalit"; python -m waitress --listen=127.0.0.1:8003 app:app
```
So‘ng monolitning `.env` faylida `CONFLICT_MODE=remote` qilib qayta ishga tushiring.

## 2. Docker bilan

```powershell
copy .env.example .env
docker compose up -d --build
```
- Monolit: http://localhost:5010
- Mikroservis: http://localhost:8003/health

## 3. Testlar

```powershell
cd monolith; python -m pytest -v
```
```powershell
cd conflict-service; python -m pytest -v
```

## 4. Benchmark

```powershell
python -m pip install waitress psutil requests
python benchmark/benchmark.py --n 300
```

## 5. Bulutga joylashtirish (Render, bepul tarif)

1. Loyihani GitHub’ga yuklang (`main` branch).
2. https://render.com → **New → Blueprint** → repozitoriyani tanlang → `render.yaml` avtomatik o‘qiladi.
3. `CONFLICT_SERVICE_URL` so‘ralganda `https://jadval-conflict-service.onrender.com` ni yozing.
4. CI/CD dan avtomatik deploy uchun: har bir servisning **Settings → Deploy Hook** URL’ini GitHub → Settings → Secrets → Actions ga
   `RENDER_DEPLOY_HOOK_MONOLITH` va `RENDER_DEPLOY_HOOK_SERVICE` nomlari bilan qo‘shing.

IaaS (virtual server) varianti uchun `docs/HISOBOT.md` dagi 1.6-bo‘limga qarang.
