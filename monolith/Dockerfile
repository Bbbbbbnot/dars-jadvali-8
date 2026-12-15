# ---- Dars jadvali monolit ilovasi ----
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=5000

WORKDIR /app

# Avval faqat bog'liqliklar -> Docker kesh qatlami qayta ishlatiladi
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

# Xavfsizlik: ilova root bo'lmagan foydalanuvchi nomidan ishlaydi
RUN useradd --create-home appuser && mkdir -p /app/instance && chown -R appuser /app
USER appuser

EXPOSE 5000
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s \
  CMD python -c "import os,urllib.request;urllib.request.urlopen(f'http://localhost:{os.environ[\"PORT\"]}/health')" || exit 1

CMD gunicorn --preload --workers 2 --bind 0.0.0.0:${PORT} --access-logfile - wsgi:app
