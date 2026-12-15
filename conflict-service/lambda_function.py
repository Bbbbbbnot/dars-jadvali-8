"""Serverless varianti: AWS Lambda + API Gateway (HTTP API) uchun handler.

Xuddi shu conflict_core moduli ishlatiladi. Joylash:
  zip function.zip lambda_function.py conflict_core.py
  Lambda runtime: Python 3.12, handler: lambda_function.handler
  API Gateway: POST /api/v1/conflicts/{check,scan} -> shu funksiya
"""
import hmac
import json
import os

from conflict_core import ValidationError, check, scan, validate_lesson, validate_lessons


def _resp(status, body):
    return {"statusCode": status, "headers": {"Content-Type": "application/json"},
            "body": json.dumps(body, ensure_ascii=False)}


def handler(event, context):
    headers = {k.lower(): v for k, v in (event.get("headers") or {}).items()}
    api_key = os.environ.get("CONFLICT_API_KEY")
    if api_key and not hmac.compare_digest(headers.get("x-api-key", ""), api_key):
        return _resp(401, {"error": "Ruxsat yo'q"})
    path = event.get("rawPath") or event.get("path") or ""
    try:
        body = json.loads(event.get("body") or "{}")
        if not isinstance(body, dict):
            raise ValidationError("JSON obyekt kutilgan")
        if path.endswith("/scan"):
            return _resp(200, scan(validate_lessons(body.get("lessons"))))
        if path.endswith("/check"):
            return _resp(200, check(validate_lesson(body.get("lesson")),
                                    validate_lessons(body.get("existing", []), "existing")))
        return _resp(404, {"error": "Topilmadi"})
    except (ValidationError, json.JSONDecodeError) as exc:
        return _resp(400, {"error": str(exc)})
