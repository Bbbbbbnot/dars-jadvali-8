import json

import lambda_function


def L(id, kun=1, juftlik=1, oqt=1, aud=1, guruh="KI-21", **kw):
    return {"id": id, "kun": kun, "juftlik": juftlik, "oqituvchi_id": oqt, "auditoriya_id": aud, "guruh": guruh, **kw}


def test_health(client):
    assert client.get("/health").get_json()["status"] == "ok"


def test_kalitsiz_401(client):
    assert client.post("/api/v1/conflicts/check", json={}).status_code == 401
    assert client.post("/api/v1/conflicts/check", json={}, headers={"X-API-Key": "xato"}).status_code == 401


def test_check(client, auth):
    body = {"lesson": L(None, aud=2, fan="Bulutli hisoblash"), "existing": [L(1, oqt=9, aud=2, guruh="DI-23")]}
    r = client.post("/api/v1/conflicts/check", json=body, headers=auth)
    data = r.get_json()
    assert r.status_code == 200 and data["ok"] is False
    assert [c["type"] for c in data["conflicts"]] == ["auditoriya"]
    assert float(r.headers["X-Process-Time-ms"]) >= 0


def test_check_toza(client, auth):
    body = {"lesson": L(None, juftlik=2), "existing": [L(1)]}
    assert client.post("/api/v1/conflicts/check", json=body, headers=auth).get_json()["ok"] is True


def test_scan(client, auth):
    lessons = [L(1), L(2, oqt=2, aud=2, guruh="KI-22"), L(3, oqt=1, aud=3, guruh="DI-23", hafta="har"),
               L(4, juftlik=2, talabalar_soni=40, sigim=30)]
    data = client.post("/api/v1/conflicts/scan", json={"lessons": lessons}, headers=auth).get_json()
    assert data["count"] == 2 and data["by_type"] == {"oqituvchi": 1, "sigim": 1}


def test_validatsiya_400(client, auth):
    for body in [None, [], {"lesson": {"kun": 9}}, {"lessons": "x"}, {"lessons": [L(1, kun=0)]}]:
        url = "/api/v1/conflicts/scan" if isinstance(body, dict) and "lessons" in body else "/api/v1/conflicts/check"
        r = client.post(url, data=json.dumps(body), content_type="application/json", headers=auth)
        assert r.status_code == 400, body


def test_lambda_handler(monkeypatch):
    monkeypatch.setenv("CONFLICT_API_KEY", "k")
    ev = {"rawPath": "/api/v1/conflicts/scan", "headers": {"X-API-Key": "k"},
          "body": json.dumps({"lessons": [L(1), L(2)]})}
    r = lambda_function.handler(ev, None)
    assert r["statusCode"] == 200 and json.loads(r["body"])["count"] == 3
    assert lambda_function.handler({**ev, "headers": {}}, None)["statusCode"] == 401
    assert lambda_function.handler({**ev, "body": "{"}, None)["statusCode"] == 400
    ev2 = {"rawPath": "/api/v1/conflicts/check", "headers": {"x-api-key": "k"},
           "body": json.dumps({"lesson": L(None, juftlik=3), "existing": [L(1)]})}
    assert json.loads(lambda_function.handler(ev2, None)["body"])["ok"] is True
