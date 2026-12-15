import pytest

from toqnashuv import ValidationError, check, scan, validate_lesson, weeks_overlap


def L(id=None, kun=1, juftlik=1, oqt=1, aud=1, guruh="KI-21", hafta="har", n=None, sigim=None):
    return validate_lesson({"id": id, "kun": kun, "juftlik": juftlik, "oqituvchi_id": oqt, "auditoriya_id": aud,
                            "guruh": guruh, "hafta": hafta, "talabalar_soni": n, "sigim": sigim})


def types(result):
    return sorted(c["type"] for c in result["conflicts"])


def test_toqnashuvsiz():
    r = check(L(), [L(1, oqt=2, aud=2, guruh="KI-22"), L(2, juftlik=2)])
    assert r["ok"] and r["count"] == 0


def test_auditoriya_band():
    assert types(check(L(aud=5), [L(1, oqt=2, aud=5, guruh="KI-22")])) == ["auditoriya"]


def test_oqituvchi_band():
    assert types(check(L(oqt=3), [L(1, oqt=3, aud=2, guruh="KI-22")])) == ["oqituvchi"]


def test_guruh_band_katta_kichik_harf_farqsiz():
    assert types(check(L(guruh="ki-21"), [L(1, oqt=2, aud=2, guruh="KI-21")])) == ["guruh"]


def test_hammasi_birdan():
    assert types(check(L(), [L(1)])) == ["auditoriya", "guruh", "oqituvchi"]


def test_sigim():
    r = check(L(n=40, sigim=30), [])
    assert types(r) == ["sigim"] and "30" in r["conflicts"][0]["message"]


def test_toq_va_juft_hafta_toqnashmaydi():
    assert check(L(hafta="toq"), [L(1, hafta="juft")])["ok"]
    assert not check(L(hafta="toq"), [L(1, hafta="har")])["ok"]
    assert weeks_overlap("juft", "juft") and not weeks_overlap("toq", "juft")


def test_tahrirlashda_ozi_bilan_solishtirilmaydi():
    assert check(L(7), [L(7)])["ok"]


def test_scan():
    lessons = [L(1), L(2, oqt=2, aud=2, guruh="KI-22"), L(3, oqt=2, aud=3, guruh="DI-23"),
               L(4, juftlik=3, n=50, sigim=20)]
    r = scan(lessons)
    assert r["count"] == 2 and r["by_type"] == {"oqituvchi": 1, "sigim": 1}
    assert r["conflicts"][0]["lesson_ids"] == [2, 3]


@pytest.mark.parametrize("bad", [
    {"kun": 7}, {"juftlik": 0}, {"guruh": ""}, {"hafta": "har kuni"}, {"oqituvchi_id": "x"}, {"kun": 1.5},
    {"auditoriya_id": None}, {"talabalar_soni": 0},
])
def test_validatsiya(bad):
    base = {"kun": 1, "juftlik": 1, "oqituvchi_id": 1, "auditoriya_id": 1, "guruh": "KI-21"}
    with pytest.raises(ValidationError):
        validate_lesson({**base, **bad})
