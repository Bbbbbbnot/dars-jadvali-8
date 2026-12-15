"""Jadval to'qnashuvlarini tekshirish mikroservisi (3-mustaqil ish).

REST API:
  POST /api/v1/conflicts/check  — bitta darsni mavjud darslar bilan solishtirish
  POST /api/v1/conflicts/scan   — butun jadvaldagi barcha to'qnashuvlarni topish
  GET  /health                  — holat tekshiruvi
Autentifikatsiya: CONFLICT_API_KEY o'rnatilgan bo'lsa, "X-API-Key" sarlavhasi talab qilinadi.
"""
import hmac
import logging
import os
import time

from flask import Flask, g, jsonify, request

from conflict_core import ValidationError, check, scan, validate_lesson, validate_lessons

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("conflict-service")


def create_app():
    app = Flask(__name__)
    app.json.sort_keys = False
    app.json.ensure_ascii = False
    app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024  # 2 MB

    @app.before_request
    def auth_and_timer():
        g.t0 = time.perf_counter()
        api_key = os.environ.get("CONFLICT_API_KEY")
        if request.path.startswith("/api/") and api_key:
            given = request.headers.get("X-API-Key", "")
            if not hmac.compare_digest(given, api_key):
                return jsonify(error="Ruxsat yo'q: X-API-Key noto'g'ri"), 401

    @app.after_request
    def timing(resp):
        ms = (time.perf_counter() - g.get("t0", time.perf_counter())) * 1000
        resp.headers["X-Process-Time-ms"] = f"{ms:.2f}"
        if request.path != "/health":
            log.info("%s %s %s %.2fms", request.method, request.path, resp.status_code, ms)
        return resp

    @app.get("/health")
    def health():
        return {"status": "ok", "service": "conflict-service", "version": os.environ.get("APP_VERSION", "1.0.0")}

    @app.post("/api/v1/conflicts/check")
    def check_one():
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify(error="JSON obyekt kutilgan: {lesson, existing}"), 400
        try:
            return check(validate_lesson(body.get("lesson")), validate_lessons(body.get("existing", []), "existing"))
        except ValidationError as exc:
            return jsonify(error=str(exc)), 400

    @app.post("/api/v1/conflicts/scan")
    def scan_all():
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify(error="JSON obyekt kutilgan: {lessons}"), 400
        try:
            return scan(validate_lessons(body.get("lessons")))
        except ValidationError as exc:
            return jsonify(error=str(exc)), 400

    @app.errorhandler(404)
    def nf(_e):
        return jsonify(error="Topilmadi"), 404

    @app.errorhandler(405)
    def na(_e):
        return jsonify(error="Metodga ruxsat yo'q"), 405

    @app.errorhandler(413)
    def too_big(_e):
        return jsonify(error="So'rov hajmi juda katta (2 MB dan ko'p)"), 413

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8003)))
