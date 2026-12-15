# Mustaqil ta’lim hisoboti

**Fan:** Bulutli hisoblash  
**Variant:** 8 — Universitet dars jadvali tizimi  
**Asosiy funksiyalar:** fanlar, auditoriyalar, o‘qituvchilar, dars jadvali  
**Modernizatsiya qilinadigan modul:** Jadval to‘qnashuvlarini tekshirish  
**Bajardi:** Fayzullayev Beknazar  
**Tekshirdi:** Ibrohimova Z. E.

---

## Mundarija
1. 1-mustaqil ish: monolit ilovani yaratish va bulutga joylashtirish, IaaS/PaaS/SaaS taqqoslash
2. 2-mustaqil ish: konteynerlashtirish va CI/CD
3. 3-mustaqil ish: to‘qnashuvlarni tekshirish modulini mikroservis/serverless ga ajratish
4. Umumiy texnik talablarning bajarilishi
5. Xulosa

---

## 1. Monolit ilovani yaratish va bulutga joylashtirish

### 1.1. Maqsad
Universitet dars jadvalini yurituvchi veb-ilova yaratish: fanlar, o‘qituvchilar va auditoriyalarni ro‘yxatga olish,
guruhlar uchun haftalik dars jadvalini tuzish va har bir yangi dars qo‘shilganda jadvaldagi to‘qnashuvlarni
(band auditoriya, band o‘qituvchi, guruhning bir vaqtdagi ikki darsi, auditoriya sig‘imi yetishmasligi) avtomatik
aniqlash. Ilova avval lokal muhitda, so‘ng bulutli platformada ishga tushiriladi.

### 1.2. Texnologiyalar

| Qatlam | Texnologiya | Sabab |
|---|---|---|
| Dasturlash tili | Python 3.12 | sodda, bulut platformalarining barchasida qo‘llab-quvvatlanadi |
| Veb-freymvork | Flask 3.1 | yengil, monolit va mikroservis uchun bir xil qulay |
| ORM | Flask-SQLAlchemy 3.1 | SQLite ↔ PostgreSQL o‘rtasida kodni o‘zgartirmasdan o‘tish |
| Ma’lumotlar bazasi | SQLite (lokal), PostgreSQL 16 (Docker) | `DATABASE_URL` orqali tanlanadi |
| Interfeys | Jinja2 shablonlari + CSS | tashqi kutubxonalarsiz, haftalik jadval to‘ri |
| WSGI server | gunicorn (Linux), waitress (Windows) | production rejim |
| Testlar | pytest | 42 ta avtomatik test |

### 1.3. Ma’lumotlar bazasi sxemasi (4 ta bog‘langan jadval)

```mermaid
erDiagram
    FANLAR ||--o{ DARSLAR : "o'qitiladi"
    OQITUVCHILAR ||--o{ DARSLAR : "dars beradi"
    AUDITORIYALAR ||--o{ DARSLAR : "o'tadi"
    FANLAR {
        int id PK
        string kodi UK "CS101"
        string nomi
        int kredit "1..10"
    }
    OQITUVCHILAR {
        int id PK
        string familiya
        string ism
        string kafedra
        string email UK
    }
    AUDITORIYALAR {
        int id PK
        string nomi UK "A-101"
        string bino
        int sigim "1..500"
        string turi
    }
    DARSLAR {
        int id PK
        int fan_id FK
        int oqituvchi_id FK
        int auditoriya_id FK
        string guruh "KI-21"
        int kun "1..6"
        int juftlik "1..6"
        string hafta "har/toq/juft"
        string dars_turi
        int talabalar_soni
    }
```

`darslar` jadvalida `(kun, juftlik)` bo‘yicha indeks bor — to‘qnashuvni tekshirishda faqat shu vaqtdagi darslar
o‘qiladi. Darsi bor fan, o‘qituvchi yoki auditoriyani o‘chirish taqiqlangan (yaxlitlik saqlanadi).

### 1.4. Funksionallik

| Funksiya | Marshrut | Izoh |
|---|---|---|
| Fanlar CRUD | `/fanlar`, `/fanlar/yangi`, `/fanlar/<id>/tahrirlash`, `/fanlar/<id>/ochirish` | kod formati (CS101) va takrorlanmasligi tekshiriladi |
| O‘qituvchilar CRUD | `/oqituvchilar/...` | email formati va takrorlanmasligi |
| Auditoriyalar CRUD | `/auditoriyalar/...` | sig‘im 1..500, turi (ma’ruza / amaliy / laboratoriya / kompyuter) |
| Darslar CRUD | `/darslar/...` | saqlashdan oldin to‘qnashuv tekshiriladi |
| Qidirish va filtrlash | `?q=` (barcha ro‘yxatlar), `/darslar?guruh=&kun=` | nom, kod, familiya, kafedra, auditoriya, guruh bo‘yicha |
| Haftalik jadval | `/jadval?guruh=`, `?oqituvchi=`, `?auditoriya=` | 6 kun × 6 juftlik to‘ri, to‘qnashuvdagi darslar qizil |
| To‘qnashuvlar hisoboti | `/toqnashuvlar` | butun jadval bo‘yicha barcha to‘qnashuvlar |
| REST API | `/api/fanlar`, `/api/oqituvchilar`, `/api/auditoriyalar`, `/api/darslar`, `/api/darslar/<id>`, `/api/toqnashuvlar`, `POST /api/darslar/tekshirish`, `/health` | JSON |

### 1.5. Asosiy kod izohlari

**To‘qnashuvni tekshirish algoritmi** (`monolith/toqnashuv.py`). Ikki dars bir vaqtda deb hisoblanadi, agar
kuni va juftligi bir xil bo‘lsa va haftalari kesishsa (“har hafta” hamma bilan, “toq” va “juft” esa bir-biri
bilan kesishmaydi). Bir vaqtdagi ikki dars uchun:

```python
if a["auditoriya_id"] == b["auditoriya_id"]:   found.append("auditoriya")   # xona band
if a["oqituvchi_id"] == b["oqituvchi_id"]:     found.append("oqituvchi")    # o'qituvchi band
if a["guruh"].casefold() == b["guruh"].casefold(): found.append("guruh")    # guruhda ikki dars
if d["talabalar_soni"] > d["sigim"]:           found.append("sigim")        # xona sig'maydi
```

* `check(lesson, existing)` — yangi darsni mavjud darslar bilan solishtiradi (tahrirlashda dars o‘zi bilan
  solishtirilmaydi).
* `scan(lessons)` — butun jadvalni tekshiradi. Darslar avval `(kun, juftlik)` bo‘yicha guruhlanadi va faqat bir
  slotdagi darslar juftlab solishtiriladi: murakkablik O(n²) emas, amalda O(n + Σk²), k — bitta slotdagi darslar
  soni (odatda 3–10).
* Modul holatsiz (stateless) — bazaga murojaat qilmaydi; shuning uchun uni mikroservisga ajratish oson (3-MT).

**Konfiguratsiya** (`monolith/app.py`). Barcha maxfiy va muhitga bog‘liq qiymatlar environment variables orqali
olinadi: `SECRET_KEY`, `DATABASE_URL`, `CONFLICT_MODE`, `CONFLICT_SERVICE_URL`, `CONFLICT_API_KEY`,
`CONFLICT_FALLBACK`. Render/Heroku beradigan `postgres://` manzili avtomatik `postgresql+psycopg://` ga o‘giriladi.

**Validatsiya.** Formalar server tomonida tekshiriladi (`parse_fan`, `parse_oqituvchi`, `parse_auditoriya`,
`parse_dars`): uzunlik, fan kodi `^[A-Z]{2,5}-?\d{2,4}$`, guruh `^[A-Z]{1,6}-\d{2,4}$`, email, kun va juftlik
1..6, sig‘im va talabalar soni oralig‘i, tanlangan fan/o‘qituvchi/auditoriya mavjudligi. Xato bo‘lsa HTTP 400,
to‘qnashuv bo‘lsa HTTP 409 va sabablar ro‘yxati qaytariladi. SQL so‘rovlari ORM orqali parametrlangan.

### 1.6. Bulutga joylashtirish

**Lokal muhit:**
```
cd monolith
pip install -r requirements.txt
python app.py        →  http://127.0.0.1:5000
```

**PaaS — Render.com** (`render.yaml` blueprint):
1. Kod GitHub’ga yuklanadi.
2. Render → New → Blueprint → repozitoriy tanlanadi.
3. Render ikkita veb-servisni (`jadval-conflict-service`, `jadval-monolith`) Docker obrazidan quradi;
   `SECRET_KEY` va `CONFLICT_API_KEY` tasodifiy generatsiya qilinadi.
4. Natija (ishlab turgan manzillar):
   - Ilova: **https://jadval-monolith.onrender.com**
   - To‘qnashuv mikroservisi: **https://jadval-conflict-service.onrender.com** (`/health`)
   - Tekshiruv: `GET /health` → `{"conflict_mode":"remote","status":"ok"}`; `GET /api/toqnashuvlar` →
     `"source":"mikroservis"`, 22 ta dars, to‘qnashuv 0; band A-101 auditoriyasiga dars qo‘shishga urinish
     (`POST /api/darslar/tekshirish`) → `"ok":false`, “Auditoriya A-101 band …”.
   - Bepul tarifda servis 15 daqiqa ishlatilmasa “uxlaydi”, birinchi so‘rov ~50 s kechikishi mumkin.
   - Render bepul tarifida ish maydoniga faqat bitta bepul PostgreSQL beriladi, shuning uchun bulutdagi demo
     SQLite bilan ishlaydi (har qayta ishga tushishda demo jadval qayta yaratiladi). Doimiy baza kerak bo‘lsa,
     `DATABASE_URL` o‘zgaruvchisiga PostgreSQL manzili yoziladi — kod o‘zgarmaydi.

**IaaS — virtual server** (AWS EC2 / Google Compute Engine / Azure VM / istalgan VPS, Ubuntu 24.04):
```bash
sudo apt update && sudo apt install -y docker.io docker-compose-v2 git
git clone https://github.com/Bbbbbbnot/dars-jadvali-8.git && cd dars-jadvali-8
cp .env.example .env && nano .env          # parollarni yozing
sudo docker compose up -d --build
sudo ufw allow 22,80,5010/tcp
```
Bu yerda OT, xavfsizlik yangilanishlari, firewall, HTTPS (masalan nginx + certbot), zaxira nusxa — hammasi
foydalanuvchi (mijoz) zimmasida.

**SaaS** — ilovaning o‘zi foydalanuvchi uchun SaaS hisoblanadi: dispetcher, o‘qituvchi yoki talaba brauzer orqali
kiradi, hech narsa o‘rnatmaydi. Loyihada tayyor SaaS xizmatlardan ham foydalanildi: GitHub (kod), GitHub Actions
(CI/CD), GitHub Container Registry (obrazlar).

### 1.7. IaaS, PaaS va SaaS taqqoslash

| Mezon | IaaS (EC2 / VPS) | PaaS (Render / Heroku / App Engine) | SaaS (tayyor jadval dasturi) |
|---|---|---|---|
| Kim boshqaradi | OT, runtime, BD, ilova — foydalanuvchi | faqat kod va sozlamalar — foydalanuvchi | hammasi — provayder |
| Deploy usuli | SSH, docker compose, qo‘lda sozlash | `git push` yoki Blueprint | ro‘yxatdan o‘tish |
| Deployga ketgan vaqt (bu loyihada) | ~30–40 daqiqa (server + Docker + firewall) | ~5 daqiqa | — |
| Masshtablash | qo‘lda (yangi VM, load balancer) | slayder/avtomatik | provayder |
| Moslashuvchanlik | eng yuqori | o‘rtacha (platforma cheklovlari) | eng past (universitet qoidalarini kiritib bo‘lmasligi mumkin) |
| Xavfsizlik yangilanishlari | foydalanuvchi | provayder (OT), foydalanuvchi (kod) | provayder |
| Narx | soatbay VM narxi, doim ishlaydi | bepul tarif bor; uyquga ketadi | obuna (talaba/o‘qituvchi soniga qarab) |
| Bu loyiha uchun tavsiya | to‘liq nazorat kerak bo‘lsa | **o‘quv loyihasi uchun eng qulay** | moslashtirish kerak bo‘lmasa |

---

## 2. Konteynerlashtirish va CI/CD

### 2.1. Dockerfile (`monolith/Dockerfile`)

```dockerfile
FROM python:3.12-slim                 # kichik rasmiy obraz
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PORT=5000
WORKDIR /app
COPY requirements.txt .               # avval faqat bog'liqliklar -> kesh qatlami
RUN pip install -r requirements.txt
COPY . .
RUN useradd --create-home appuser && mkdir -p /app/instance && chown -R appuser /app
USER appuser                          # root emas — xavfsizlik
EXPOSE 5000
HEALTHCHECK ... /health               # Docker konteyner holatini kuzatadi
CMD gunicorn --preload --workers 2 --bind 0.0.0.0:${PORT} wsgi:app
```

* `requirements.txt` alohida nusxalangani sababli kod o‘zgarganda bog‘liqliklar qayta o‘rnatilmaydi.
* `${PORT}` — Render/Heroku kabi PaaS platformalar portni o‘zi beradi.
* `--preload` — ilova master jarayonda bir marta yuklanadi; ikki worker bir vaqtda jadval yaratishga urinmaydi.
* `.dockerignore` — `__pycache__`, `.env`, `*.db`, `tests/`, `.git` obrazga tushmaydi (hajm kichik, maxfiy
  ma’lumot obrazga tushmaydi).

### 2.2. Docker Compose (`docker-compose.yml`)

Uchta servis: `db` (PostgreSQL 16, healthcheck bilan), `conflict-service`, `monolith`.
`depends_on: condition: service_healthy` — monolit baza va mikroservis tayyor bo‘lgandan keyingina ishga tushadi.
Har bir servisga resurs cheklovi (`cpus`, `memory`) berilgan. Parollar `.env` faylidan olinadi.

```
docker compose up -d --build          →  http://localhost:5010
docker compose ps
docker compose logs -f monolith
```

Natija: uchala konteyner `healthy` holatda (11-skrinshot), `/health` → `"conflict_mode":"remote"`,
`/api/toqnashuvlar` → `"source":"mikroservis"`.

### 2.3. CI/CD pipeline (`.github/workflows/ci-cd.yml`)

```mermaid
flowchart LR
    A[git push / PR] --> B[test: monolith<br/>flake8 + pytest]
    A --> C[test: conflict-service<br/>flake8 + pytest]
    B & C --> D[build: Docker obrazlar<br/>→ ghcr.io]
    B & C --> E[integration:<br/>docker compose up --wait<br/>smoke test]
    D & E --> F{main branch?}
    F -- ha --> G[deploy:<br/>Render deploy hook<br/>yoki SSH → VM]
    F -- yo‘q --> H[tugadi]
```

| Bosqich | Nima qiladi |
|---|---|
| **test** (matrix: 2 servis) | Python 3.12 o‘rnatadi, pip keshidan foydalanadi, `flake8` (kod sifati) va `pytest` |
| **build** | `docker/build-push-action` bilan obrazlar; `main` ga push bo‘lsa GHCR ga `latest` va `<commit sha>` teglari bilan yuklanadi; GitHub Actions keshi ishlatiladi |
| **integration** | butun tizimni `docker compose up --wait` bilan ko‘taradi va `/health`, `/api/toqnashuvlar` ga so‘rov yuboradi; javobda `"source":"mikroservis"` borligini tekshiradi |
| **deploy** | faqat `main` ga push bo‘lganda: Render deploy hook (PaaS) yoki SSH orqali VM da `git pull && docker compose up -d --build` (IaaS) |

**Natija.** Repozitoriy: https://github.com/Bbbbbbnot/dars-jadvali-8. Birinchi push’dagi pipeline
(run #1) **1 daqiqa 19 soniyada muvaffaqiyatli** tugadi (13-skrinshot):

| Job | Holat | Vaqt |
|---|---|---:|
| Test (monolith) | ✓ | 15 s |
| Test (conflict-service) | ✓ | 12 s |
| Build image (monolith) → ghcr.io | ✓ | 32 s |
| Build image (conflict-service) → ghcr.io | ✓ | 38 s |
| Integration (docker compose) | ✓ | 52 s |
| Deploy | ✓ | 5 s |

Docker obrazlari GitHub Container Registry’ga yuklandi: `ghcr.io/bbbbbbnot/dars-jadvali-monolith`,
`ghcr.io/bbbbbbnot/dars-jadvali-conflict-service`.

Kerakli GitHub Secrets: `RENDER_DEPLOY_HOOK_MONOLITH`, `RENDER_DEPLOY_HOOK_SERVICE` (PaaS) yoki
`SSH_HOST`, `SSH_USER`, `SSH_KEY` (IaaS). Secrets bo‘lmasa deploy bosqichi ogohlantirish beradi, lekin
pipeline yiqilmaydi.

---

## 3. Monolitni qisman mikroservis/serverless arxitekturaga o‘tkazish

### 3.1. Nima uchun aynan “to‘qnashuvlarni tekshirish” moduli?
* Holatsiz (stateless) — bazaga murojaat qilmaydi, faqat kiruvchi darslar ro‘yxatidan natija hisoblaydi →
  ajratish oson.
* Jadval tuzish davrida (semestr boshi) bu modulga yuklama keskin oshadi — uni alohida masshtablash foydali.
* Tekshirish qoidalari tez-tez o‘zgaradi (yangi qoida: o‘qituvchining kunlik maksimal juftligi, binolar orasidagi
  o‘tish vaqti va h.k.) → modulni monolitni qayta deploy qilmasdan yangilash mumkin.
* Boshqa tizimlar (imtihon jadvali, mobil ilova, avtomatik jadval generatori) ham shu servisdan foydalanishi mumkin.

### 3.2. Arxitektura: oldin va keyin

**Oldin (monolit):**
```mermaid
flowchart LR
    U[Foydalanuvchi<br/>brauzer] -->|HTTP| M
    subgraph M[Monolit Flask ilova]
      UI[Veb-interfeys<br/>haftalik jadval] --> BL[Fanlar / O'qituvchilar /<br/>Auditoriyalar / Darslar CRUD]
      BL --> F[To'qnashuvlarni<br/>tekshirish moduli]
    end
    BL --> DB[(PostgreSQL / SQLite)]
```

**Keyin (modernizatsiya):**
```mermaid
flowchart LR
    U[Foydalanuvchi<br/>brauzer] -->|HTTP| M
    subgraph M[Monolit Flask ilova]
      UI[Veb-interfeys<br/>haftalik jadval] --> BL[Fanlar / O'qituvchilar /<br/>Auditoriyalar / Darslar CRUD]
      BL --> GW[conflict_client<br/>gateway]
    end
    BL --> DB[(PostgreSQL)]
    GW -->|REST API<br/>POST /api/v1/conflicts/check<br/>POST /api/v1/conflicts/scan<br/>X-API-Key| S[To'qnashuv mikroservisi<br/>Flask + gunicorn<br/>Docker konteyner]
    GW -.->|alternativa| L[AWS Lambda<br/>+ API Gateway<br/>serverless]
    GW -.->|servis ishlamasa:<br/>zaxira| F[lokal modul]
```

### 3.3. Mikroservis API spetsifikatsiyasi

`POST /api/v1/conflicts/check` — sarlavha: `X-API-Key: <kalit>`

So‘rov (monolit faqat shu kun va juftlikdagi darslarni yuboradi):
```json
{"lesson": {"id": null, "kun": 1, "juftlik": 1, "hafta": "har", "oqituvchi_id": 3,
            "auditoriya_id": 1, "guruh": "DI-23", "talabalar_soni": 28, "sigim": 120,
            "fan": "Ma'lumotlar bazasi", "auditoriya": "A-101"},
 "existing": [{"id": 1, "kun": 1, "juftlik": 1, "hafta": "har", "oqituvchi_id": 1,
               "auditoriya_id": 1, "guruh": "KI-21", "fan": "Dasturlash asoslari"}, "..."]}
```
Javob:
```json
{"ok": false, "count": 1,
 "conflicts": [{"type": "auditoriya", "with_id": 1,
                "message": "Auditoriya A-101 band: Dushanba, 1-juftlik (08:30–09:50) — #1 Dasturlash asoslari (KI-21)"}]}
```

| Endpoint | Metod | Javob kodlari |
|---|---|---|
| `/api/v1/conflicts/check` | POST | 200 — natija; 400 — validatsiya xatosi; 401 — kalit noto‘g‘ri |
| `/api/v1/conflicts/scan` | POST | butun jadval (≤5000 dars): `{ok, total_lessons, count, by_type, conflicts}` |
| `/health` | GET | 200 `{"status":"ok"}` |

Har javobda `X-Process-Time-ms` sarlavhasi — servis ichidagi ishlov berish vaqti. So‘rov hajmi 2 MB bilan
cheklangan (413).

### 3.4. Monolit tomonidagi o‘zgarish (`monolith/conflict_client.py`)

```python
def _run(local_fn, path, payload):
    if CONFLICT_MODE == "remote":
        try:
            data = _post(path, payload)           # requests.Session().post(...) — keep-alive
            data["source"] = "mikroservis"
        except requests.RequestException:
            if CONFLICT_FALLBACK == "1":
                data = local_fn()                 # servis ishlamasa — lokal tekshiruv (graceful degradation)
            else:
                raise ConflictServiceError        # foydalanuvchiga xabar, dars saqlanmaydi / 503
    else:
        data = local_fn()
```

Monolitning qolgan kodi o‘zgarmadi — u faqat `conflict_client.check()` va `conflict_client.scan()` ni chaqiradi.
Rejim `CONFLICT_MODE` environment o‘zgaruvchisi bilan almashtiriladi, ya’ni ikkala arxitekturani bir xil kod bilan
solishtirish mumkin. Kalit `hmac.compare_digest` bilan solishtiriladi (timing hujumidan himoya).

### 3.5. Serverless varianti (`conflict-service/lambda_function.py`)

Xuddi shu `conflict_core.py` AWS Lambda funksiyasi sifatida ishlaydi:
```
zip function.zip lambda_function.py conflict_core.py
Runtime: Python 3.12   Handler: lambda_function.handler
API Gateway (HTTP API): POST /api/v1/conflicts/check, POST /api/v1/conflicts/scan → Lambda
Environment: CONFLICT_API_KEY=...
```
Shundan so‘ng monolitda `CONFLICT_SERVICE_URL=https://<api-id>.execute-api.<region>.amazonaws.com` qilinadi.
Handler `tests/test_service.py::test_lambda_handler` testi bilan tekshirilgan.

### 3.6. Natijalar: javob vaqti va resurs sarfi

O‘lchash: `benchmark/benchmark.py`. Har ikki variant bir xil kompyuterda, waitress WSGI serverida (8 oqim),
SQLite bazasi va 22 ta darslik demo jadval bilan ishga tushirildi; har bir endpointga 300 ta ketma-ket va 300 ta
parallel (10 oqim) so‘rov yuborildi. Muhit: Windows 11, Python 3.12.8, 8 CPU.

**1-o‘lchov — `GET /api/toqnashuvlar` (butun jadvalni tekshirish):**

| Ko‘rsatkich | Monolit | Monolit + mikroservis | Farq |
|---|---:|---:|---:|
| O‘rtacha javob vaqti, ms | 2.75 | 4.84 | +76% |
| Median (p50), ms | 2.64 | 4.74 | +80% |
| p95, ms | 3.33 | 5.65 | +70% |
| Maksimal, ms | 5.33 | 8.92 | +67% |
| O‘tkazuvchanlik, so‘rov/s (10 parallel) | 211.8 | 159.0 | −25% |
| Xatolar | 0 | 0 | — |
| Xotira (RSS), MB | 67.5 | 106.6 | +58% |
| CPU vaqti, s | 2.97 | 4.61 | +55% |
| Jarayonlar soni | 1 | 2 | +100% |

**2-o‘lchov — `POST /api/darslar/tekshirish` (bitta yangi darsni tekshirish):**

| Ko‘rsatkich | Monolit | Monolit + mikroservis | Farq |
|---|---:|---:|---:|
| O‘rtacha javob vaqti, ms | 5.56 | 8.37 | +51% |
| Median (p50), ms | 4.78 | 8.16 | +71% |
| p95, ms | 9.78 | 10.67 | +9% |
| Maksimal, ms | 23.52 | 13.6 | −42% |
| O‘tkazuvchanlik, so‘rov/s (10 parallel) | 122.7 | 136.9 | +12% |
| Xatolar | 0 | 0 | — |
| Xotira (RSS), MB | 67.7 | 106.3 | +57% |
| CPU vaqti, s | 4.64 | 6.01 | +30% |
| Jarayonlar soni | 1 | 2 | +100% |

Mikroservisning o‘ziga to‘g‘ridan-to‘g‘ri so‘rov (scan, 22 ta dars): o‘rtacha 2.2 ms, p95 3.04 ms.

*(Natijalar `benchmark/natijalar.json` va `benchmark/natijalar.md` da.)*

**Optimallashtirish: N+1 so‘rov muammosi.** Birinchi o‘lchovda `GET /api/toqnashuvlar` ikkala rejimda ham
sekin edi (monolit — o‘rtacha 17.15 ms, mikroservis bilan — 13.58 ms). Sababi: har bir dars uchun fan, o‘qituvchi
va auditoriya alohida SQL so‘rov bilan yuklanardi (22 dars → 66 ta qo‘shimcha so‘rov). `joinedload` bilan hammasi
bitta JOIN so‘roviga keltirildi va javob vaqti 17.15 ms → 2.75 ms ga (≈6 marta) tushdi. Bu natija shuni
ko‘rsatadiki, arxitekturani o‘zgartirishdan oldin bazaga murojaatlarni optimallashtirish ko‘proq foyda berishi
mumkin.

**3-o‘lchov — Docker konteynerlarida** (`docker compose up -d --build`, Docker Desktop / WSL2; monolitga 300 ta
so‘rovdan keyin `docker stats --no-stream`):

| Konteyner | Xotira | Xotira limiti | Obraz hajmi |
|---|---:|---:|---:|
| monolith (gunicorn, 2 worker) | 88.3 MiB | 512 MiB | 249 MB |
| conflict-service (gunicorn, 2 worker) | 54.5 MiB | 256 MiB | 187 MB |
| db (PostgreSQL 16-alpine) | 37.3 MiB | — | 435 MB |
| **Jami** | **≈180 MiB** | | |

Mikroservisni ajratish konteyner muhitida qo‘shimcha ~55 MiB xotira va 187 MB obraz talab qildi
(to‘liq natija: `benchmark/docker_stats.txt`).

### 3.7. Tahlil

* **Javob vaqti.** Mikroservis varianti har bir tekshiruvga qo‘shimcha tarmoq so‘rovi (darslarni JSON ga
  o‘girish + HTTP) qo‘shadi: butun jadval uchun ~2.1 ms, bitta dars uchun ~2.8 ms. Foydalanuvchi uchun bu
  sezilmaydi.
* **Trafikni kamaytirish.** Yangi darsni tekshirishda monolit servisga butun jadvalni emas, faqat shu kun va
  juftlikdagi darslarni yuboradi — so‘rov hajmi jadval kattalashgani bilan deyarli o‘smaydi.
* **Resurs.** Ikkinchi jarayon qo‘shimcha ~39 MB xotira va ko‘proq CPU (serializatsiya) talab qiladi.
* **O‘tkazuvchanlik.** Bitta mashinada butun jadval tekshiruvida kamaydi, chunki ikkala jarayon bir xil CPU uchun
  raqobatlashadi. Bulutda esa mikroservisni alohida masshtablash mumkin (semestr boshida faqat to‘qnashuv
  servisini 3 nusxada ishga tushirish yoki Lambda’da avtomatik masshtablash).
* **Ishonchlilik.** Servis o‘chib qolsa, monolit `CONFLICT_FALLBACK=1` rejimida lokal tekshiruvga o‘tadi —
  jadval tuzish to‘xtab qolmaydi (test: `test_remote_zaxira`). `CONFLICT_FALLBACK=0` bo‘lsa, dars
  tekshiruvsiz saqlanmaydi.

| Mezon | Monolit | Monolit + mikroservis / serverless |
|---|---|---|
| Javob vaqti | eng past | +2–3 ms tarmoq xarajati |
| Resurs sarfi | kam | ko‘proq (2 jarayon) |
| Mustaqil deploy | yo‘q — butun ilova | tekshirish qoidalari alohida yangilanadi |
| Mustaqil masshtablash | yo‘q | bor (semestr boshidagi yuklama) |
| Qayta foydalanish | faqat shu ilova | imtihon jadvali, mobil ilova ham ishlatadi |
| Nosozlikni izolyatsiya qilish | bitta xato hammasini to‘xtatadi | zaxira mexanizmi bor |
| Murakkablik | oddiy | tarmoq, API kaliti, monitoring kerak |

---

## 4. Umumiy texnik talablarning bajarilishi

| Talab | Bajarilishi |
|---|---|
| Monolit arxitektura | `monolith/` — yagona Flask ilova |
| Ma’lumotlar bazasi | SQLite / PostgreSQL; 4 ta bog‘langan jadval: `fanlar`, `oqituvchilar`, `auditoriyalar`, `darslar` |
| Funksionallik | 4 ta obyekt uchun to‘liq CRUD (16 ta operatsiya), qidirish va filtrlash, haftalik jadval, to‘qnashuvlar hisoboti |
| Foydalanuvchi interfeysi | 13 ta HTML sahifa, haftalik jadval to‘ri |
| Bulutga joylashtirish | `render.yaml` (PaaS), IaaS yo‘riqnomasi, CI/CD deploy bosqichi |
| Docker | `Dockerfile` ×2, `.dockerignore` ×2, `docker-compose.yml` |
| CI/CD | GitHub Actions: lint, test, build, push, integratsion test, deploy |
| Microservices/Serverless | `conflict-service/` (Flask) + `lambda_function.py` (AWS Lambda) |
| API | Monolit ↔ servis: `POST /api/v1/conflicts/check`, `POST /api/v1/conflicts/scan` (REST, JSON) |
| Xavfsizlik | environment variables, `.env` gitga tushmaydi, API kaliti, root bo‘lmagan konteyner foydalanuvchisi, server tomonida validatsiya, so‘rov hajmi cheklovi, ORM (SQL injection’dan himoya) |
| Tahlil | 3.6–3.7 bo‘limlar, `benchmark/` |
| Testlar | monolit — 35 ta, mikroservis — 7 ta (hammasi o‘tadi) |

## 5. Skrinshotlar

| | |
|---|---|
| Bosh sahifa ![](screenshots/01-bosh-sahifa.jpg) | Haftalik jadval (KI-21 guruhi) ![](screenshots/02-haftalik-jadval.jpg) |
| Darslarni qidirish ![](screenshots/03-darslar-qidirish.jpg) | O‘qituvchilar ro‘yxati ![](screenshots/04-oqituvchilar.jpg) |
| Yangi dars: to‘qnashuv aniqlandi (HTTP 409) ![](screenshots/05-toqnashuv-aniqlandi.jpg) | Jadvalda to‘qnashuvdagi darslar qizil ![](screenshots/06-jadvalda-toqnashuv.jpg) |
| To‘qnashuvlar hisoboti ![](screenshots/07-toqnashuvlar-hisoboti.jpg) | Tekshiruv mikroservis orqali ![](screenshots/08-mikroservis-rejimi.jpg) |
| Docker’dagi ilova (PostgreSQL + mikroservis) ![](screenshots/09-docker-ilova.jpg) | REST API javobi ![](screenshots/10-rest-api-javob.jpg) |
| Docker Desktop: 3 ta konteyner ![](screenshots/11-docker-desktop-konteynerlar.jpg) | GitHub repozitoriy ![](screenshots/12-github-repozitoriy.jpg) |
| GitHub Actions: CI/CD pipeline muvaffaqiyatli ![](screenshots/13-github-actions-pipeline.jpg) | Render.com: Blueprint (2 servis, Deployed) ![](screenshots/14-render-blueprint.jpg) |
| Bulutdagi ilova (jadval-monolith.onrender.com, tekshiruv: mikroservis) ![](screenshots/15-render-bulutda-ilova.jpg) | |

## 6. Xulosa

1. Universitet dars jadvali uchun monolit veb-ilova yaratildi: 4 ta bog‘langan jadval, CRUD, qidiruv, haftalik
   jadval ko‘rinishi, REST API. Har bir yangi dars saqlanishidan oldin auditoriya, o‘qituvchi, guruh va sig‘im
   bo‘yicha to‘qnashuvga tekshiriladi; toq/juft hafta darslari to‘g‘ri hisobga olinadi.
2. IaaS, PaaS va SaaS modellari taqqoslandi: o‘quv loyihasi uchun PaaS (Render) eng tez va arzon yo‘l, IaaS esa
   to‘liq nazorat beradi, lekin ma’muriy ishni talab qiladi.
3. Ilova Docker obraziga joylandi, `docker compose` bilan butun tizim (PostgreSQL + mikroservis + monolit) bitta
   buyruqda ishga tushadi. GitHub Actions har bir push’da kodni tekshiradi, testlaydi, obraz yaratadi,
   integratsion test o‘tkazadi va deploy qiladi.
4. To‘qnashuvlarni tekshirish moduli alohida mikroservisga (va serverless variantga) ajratildi; monolit u bilan
   REST API orqali bog‘lanadi, servis ishlamasa lokal zaxira mavjud.
5. O‘lchovlar ko‘rsatdiki, mikroservis bitta tekshiruvga ~2–3 ms va ~39 MB xotira qo‘shadi, ammo modulni mustaqil
   yangilash va semestr boshidagi yuklamada alohida masshtablash imkonini beradi. N+1 so‘rovlarni bartaraf etish
   javob vaqtini 6 marta qisqartirdi — bu arxitektura tanlovidan ham kattaroq ta’sir. Kichik tizim uchun monolit
   samaraliroq; yuklama va jamoa o‘sganda mikroservis afzalliklari ustun keladi.
