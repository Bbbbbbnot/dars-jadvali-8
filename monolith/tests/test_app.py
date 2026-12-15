import conflict_client
from models import Dars, Fan, db


def test_sahifalar(client):
    for url in ["/", "/jadval", "/jadval?guruh=KI-22", "/jadval?oqituvchi=1", "/jadval?auditoriya=1", "/darslar",
                "/fanlar", "/oqituvchilar", "/auditoriyalar", "/toqnashuvlar", "/darslar/yangi", "/fanlar/yangi",
                "/oqituvchilar/yangi", "/auditoriyalar/yangi", "/darslar/1/tahrirlash"]:
        assert client.get(url).status_code == 200, url


def test_demo_jadval_toza(client):
    r = client.get("/api/toqnashuvlar").get_json()
    assert r["ok"] and r["total_lessons"] == 22 and r["source"] == "lokal modul"


def test_qidiruv(client):
    assert "Bulutli hisoblash" in client.get("/fanlar?q=bulut").get_data(as_text=True)
    assert "Ingliz tili" not in client.get("/fanlar?q=bulut").get_data(as_text=True)
    assert "Usmonov" in client.get("/oqituvchilar?q=tizim").get_data(as_text=True)
    html = client.get("/darslar?q=A-101&kun=1").get_data(as_text=True)
    assert "Dasturlash asoslari" in html and "Ingliz tili" not in html


def test_fan_crud(client, app):
    r = client.post("/fanlar/yangi", data={"kodi": "cs 400", "nomi": "Sun’iy intellekt", "kredit": "5"})
    assert r.status_code == 302
    fan = Fan.query.filter_by(kodi="CS400").one()
    client.post(f"/fanlar/{fan.id}/tahrirlash", data={"kodi": "CS400", "nomi": "AI asoslari", "kredit": "6"})
    assert db.session.get(Fan, fan.id).kredit == 6
    assert client.post("/fanlar/yangi", data={"kodi": "CS400", "nomi": "Takror", "kredit": "5"}).status_code == 400
    client.post(f"/fanlar/{fan.id}/ochirish")
    assert db.session.get(Fan, fan.id) is None


def test_fan_validatsiya(client):
    r = client.post("/fanlar/yangi", data={"kodi": "!!", "nomi": "x", "kredit": "20"})
    assert r.status_code == 400
    html = r.get_data(as_text=True)
    assert "Fan kodi" in html and "Kredit" in html


def test_darsi_bor_fan_ochirilmaydi(client):
    client.post("/fanlar/1/ochirish")
    assert db.session.get(Fan, 1) is not None


def test_oqituvchi_va_auditoriya_crud(client):
    assert client.post("/oqituvchilar/yangi", data={"familiya": "Sobirov", "ism": "Ulug‘bek", "kafedra": "Fizika",
                                                    "email": "u.sobirov@univ.uz"}).status_code == 302
    assert client.post("/oqituvchilar/yangi", data={"familiya": "X", "ism": "Y", "kafedra": "",
                                                    "email": "yomon"}).status_code == 400
    assert client.post("/auditoriyalar/yangi", data={"nomi": "d-100", "bino": "D bino", "sigim": "40",
                                                     "turi": "amaliy"}).status_code == 302
    assert client.post("/auditoriyalar/yangi", data={"nomi": "D-100", "bino": "D bino", "sigim": "40",
                                                     "turi": "amaliy"}).status_code == 400


def dars(**kw):
    base = {"fan_id": "1", "oqituvchi_id": "5", "auditoriya_id": "5", "guruh": "KI-21", "kun": "6", "juftlik": "1",
            "hafta": "har", "dars_turi": "amaliy", "talabalar_soni": "25"}
    return {**base, **kw}


def test_dars_qoshish_toqnashuvsiz(client):
    r = client.post("/darslar/yangi", data=dars())
    assert r.status_code == 302
    assert Dars.query.filter_by(kun=6).count() == 1


def test_dars_toqnashuv_rad_etiladi(client):
    # Dushanba 1-juftlik: A-101 da KI-21 (Aliyev) darsi bor
    r = client.post("/darslar/yangi", data=dars(kun="1", juftlik="1", auditoriya_id="1", guruh="KI-22",
                                                oqituvchi_id="5"))
    assert r.status_code == 409
    assert "Auditoriya A-101 band" in r.get_data(as_text=True)
    assert Dars.query.count() == 22


def test_dars_majburan_saqlash(client):
    data = dars(kun="1", juftlik="1", auditoriya_id="1", guruh="KI-22", majburan="on")
    assert client.post("/darslar/yangi", data=data).status_code == 302
    r = client.get("/api/toqnashuvlar").get_json()
    assert r["count"] == 2 and set(r["by_type"]) == {"auditoriya", "guruh"}


def test_dars_tahrirlash_ozi_bilan_toqnashmaydi(client):
    d = db.session.get(Dars, 1)
    form = dars(fan_id=d.fan_id, oqituvchi_id=d.oqituvchi_id, auditoriya_id=d.auditoriya_id, guruh=d.guruh,
                kun=d.kun, juftlik=d.juftlik, talabalar_soni="26")
    assert client.post("/darslar/1/tahrirlash", data=form).status_code == 302
    assert db.session.get(Dars, 1).talabalar_soni == 26


def test_sigim_toqnashuvi(client):
    r = client.post("/darslar/yangi", data=dars(auditoriya_id="4", talabalar_soni="35"))  # B-312: 20 o'rin
    html = r.get_data(as_text=True)
    assert r.status_code == 409 and ">sigim<" in html and "imi 20 o" in html


def test_dars_validatsiya(client):
    r = client.post("/darslar/yangi", data=dars(guruh="??", kun="9", fan_id="999"))
    assert r.status_code == 400


def test_dars_ochirish(client):
    client.post("/darslar/1/ochirish")
    assert db.session.get(Dars, 1) is None


def test_api(client):
    assert client.get("/health").get_json()["status"] == "ok"
    assert len(client.get("/api/fanlar").get_json()) == 6
    assert len(client.get("/api/oqituvchilar").get_json()) == 5
    assert len(client.get("/api/auditoriyalar").get_json()) == 5
    assert len(client.get("/api/darslar?guruh=ki-21").get_json()) == 8
    assert client.get("/api/darslar/1").get_json()["fan"]["kodi"] == "CS101"
    assert client.get("/api/darslar/999").status_code == 404


def test_api_tekshirish(client):
    ok = client.post("/api/darslar/tekshirish", json=dars()).get_json()
    assert ok["ok"] is True
    bad = client.post("/api/darslar/tekshirish", json=dars(kun=1, juftlik=1, auditoriya_id=1)).get_json()
    assert bad["ok"] is False and bad["count"] >= 1
    assert client.post("/api/darslar/tekshirish", json={"kun": 1}).status_code == 400


class FakeResp:
    def __init__(self, data, status=200):
        self._data, self.status_code = data, status

    def json(self):
        return self._data

    def raise_for_status(self):
        pass


def test_remote_rejim(client, monkeypatch):
    calls = []

    def fake_post(url, json, headers, timeout):
        calls.append((url, headers))
        return FakeResp({"ok": True, "count": 0, "conflicts": [], "total_lessons": len(json.get("lessons", []))})

    monkeypatch.setenv("CONFLICT_MODE", "remote")
    monkeypatch.setenv("CONFLICT_API_KEY", "k")
    monkeypatch.setattr(conflict_client._session, "post", fake_post)
    r = client.get("/api/toqnashuvlar").get_json()
    assert r["source"] == "mikroservis" and r["total_lessons"] == 22
    assert calls[0][0].endswith("/api/v1/conflicts/scan") and calls[0][1]["X-API-Key"] == "k"


def test_remote_zaxira(client, monkeypatch):
    import requests

    def down(*a, **kw):
        raise requests.ConnectionError("servis o'chiq")

    monkeypatch.setenv("CONFLICT_MODE", "remote")
    monkeypatch.setattr(conflict_client._session, "post", down)
    assert client.get("/api/toqnashuvlar").get_json()["source"] == "lokal modul (zaxira)"
    monkeypatch.setenv("CONFLICT_FALLBACK", "0")
    assert client.get("/api/toqnashuvlar").status_code == 503
    r = client.post("/darslar/yangi", data=dars())
    assert r.status_code == 400 and Dars.query.count() == 22
