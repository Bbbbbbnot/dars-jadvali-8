"""To'qnashuvlarni tekshirish uchun "darvoza" (gateway).

CONFLICT_MODE=local  -> monolit ichidagi toqnashuv moduli (1-2 MT)
CONFLICT_MODE=remote -> alohida mikroservisga REST API orqali murojaat (3-MT)

Remote rejimda servis ishlamay qolsa va CONFLICT_FALLBACK=1 bo'lsa,
lokal tekshiruvga qaytiladi (graceful degradation).
"""
import logging
import os
import time

import requests

import toqnashuv

log = logging.getLogger(__name__)
# Ulanishlar havzasi (keep-alive): har so'rovda yangi TCP ulanish ochilmaydi
_session = requests.Session()


class ConflictServiceError(RuntimeError):
    pass


def mode():
    return os.environ.get("CONFLICT_MODE", "local").lower()


def _post(path, payload):
    url = os.environ.get("CONFLICT_SERVICE_URL", "http://localhost:8003").rstrip("/")
    headers = {}
    api_key = os.environ.get("CONFLICT_API_KEY")
    if api_key:
        headers["X-API-Key"] = api_key
    timeout = float(os.environ.get("CONFLICT_TIMEOUT", "3"))
    resp = _session.post(f"{url}{path}", json=payload, headers=headers, timeout=timeout)
    if resp.status_code == 400:
        raise toqnashuv.ValidationError(resp.json().get("error", "Noto'g'ri so'rov"))
    resp.raise_for_status()
    return resp.json()


def _run(local_fn, path, payload):
    started = time.perf_counter()
    if mode() == "remote":
        try:
            data = _post(path, payload)
            data["source"] = "mikroservis"
        except requests.RequestException as exc:
            if os.environ.get("CONFLICT_FALLBACK", "1") != "1":
                raise ConflictServiceError(f"To'qnashuv servisi bilan aloqa yo'q: {exc}") from exc
            log.warning("To'qnashuv servisi ishlamayapti, lokal tekshiruvga o'tildi: %s", exc)
            data = local_fn()
            data["source"] = "lokal modul (zaxira)"
    else:
        data = local_fn()
        data["source"] = "lokal modul"
    data["elapsed_ms"] = round((time.perf_counter() - started) * 1000, 2)
    return data


def check(lesson, existing):
    """Bitta darsni mavjud darslar bilan solishtiradi."""
    return _run(
        lambda: toqnashuv.check(toqnashuv.validate_lesson(lesson), toqnashuv.validate_lessons(existing, "existing")),
        "/api/v1/conflicts/check", {"lesson": lesson, "existing": existing})


def scan(lessons):
    """Butun jadvalni tekshiradi."""
    return _run(lambda: toqnashuv.scan(toqnashuv.validate_lessons(lessons)),
                "/api/v1/conflicts/scan", {"lessons": lessons})
