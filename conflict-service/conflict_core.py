"""To'qnashuv mikroservisining yadrosi — monolitdagi toqnashuv.py moduli bilan bir xil mantiq.

Holatsiz (stateless): bazaga murojaat qilmaydi, faqat kiruvchi darslar ro'yxati bilan ishlaydi.
Shu sababli uni monolitdan mikroservis yoki serverless funksiyaga ajratish oson.

Dars (lesson) — lug'at:
  id              int | None   (yangi dars uchun None)
  kun             1..6         (1 = Dushanba ... 6 = Shanba)
  juftlik         1..6         (para raqami)
  hafta           "har" | "toq" | "juft"   (har hafta / toq haftalar / juft haftalar)
  oqituvchi_id    int
  auditoriya_id   int
  guruh           str          (masalan "KI-21")
  talabalar_soni  int | None
  sigim           int | None   (auditoriya sig'imi)
  fan, oqituvchi, auditoriya   str | None  (xabarlar uchun nomlar)

To'qnashuv turlari:
  auditoriya — bir xonada bir vaqtda ikki dars
  oqituvchi  — bir o'qituvchi bir vaqtda ikki joyda
  guruh      — bir guruhning bir vaqtda ikki darsi
  sigim      — talabalar soni auditoriya sig'imidan ko'p
"""

KUNLAR = {1: "Dushanba", 2: "Seshanba", 3: "Chorshanba", 4: "Payshanba", 5: "Juma", 6: "Shanba"}
JUFTLIKLAR = {1: "08:30–09:50", 2: "10:00–11:20", 3: "11:30–12:50",
              4: "13:30–14:50", 5: "15:00–16:20", 6: "16:30–17:50"}
HAFTALAR = ("har", "toq", "juft")
MAX_LESSONS = 5000


class ValidationError(ValueError):
    pass


def _int(d, key, lo, hi, required=True):
    v = d.get(key)
    if v is None or v == "":
        if required:
            raise ValidationError(f"'{key}' majburiy")
        return None
    if isinstance(v, bool):
        raise ValidationError(f"'{key}' butun son bo'lishi kerak")
    if isinstance(v, float) and not v.is_integer():
        raise ValidationError(f"'{key}' butun son bo'lishi kerak")
    try:
        n = int(v)
    except (TypeError, ValueError):
        raise ValidationError(f"'{key}' butun son bo'lishi kerak") from None
    if not lo <= n <= hi:
        raise ValidationError(f"'{key}' {lo}..{hi} oralig'ida bo'lishi kerak")
    return n


def validate_lesson(d):
    """Bitta darsni tekshiradi va normallashtirilgan nusxasini qaytaradi."""
    if not isinstance(d, dict):
        raise ValidationError("Dars JSON obyekt bo'lishi kerak")
    out = {
        "id": _int(d, "id", 1, 2**31, required=False),
        "kun": _int(d, "kun", 1, 6),
        "juftlik": _int(d, "juftlik", 1, 6),
        "oqituvchi_id": _int(d, "oqituvchi_id", 1, 2**31),
        "auditoriya_id": _int(d, "auditoriya_id", 1, 2**31),
        "talabalar_soni": _int(d, "talabalar_soni", 1, 1000, required=False),
        "sigim": _int(d, "sigim", 1, 1000, required=False),
    }
    hafta = d.get("hafta") or "har"
    if hafta not in HAFTALAR:
        raise ValidationError("'hafta' har/toq/juft bo'lishi kerak")
    out["hafta"] = hafta
    guruh = str(d.get("guruh") or "").strip()
    if not 1 <= len(guruh) <= 20:
        raise ValidationError("'guruh' 1..20 belgidan iborat bo'lishi kerak")
    out["guruh"] = guruh
    for k in ("fan", "oqituvchi", "auditoriya"):
        v = d.get(k)
        out[k] = str(v)[:120] if v else None
    return out


def validate_lessons(items, name="lessons"):
    if not isinstance(items, list):
        raise ValidationError(f"'{name}' massiv bo'lishi kerak")
    if len(items) > MAX_LESSONS:
        raise ValidationError(f"'{name}' {MAX_LESSONS} tadan ko'p bo'lmasligi kerak")
    out = []
    for i, it in enumerate(items):
        try:
            out.append(validate_lesson(it))
        except ValidationError as exc:
            raise ValidationError(f"{name}[{i}]: {exc}") from None
    return out


def weeks_overlap(a, b):
    """'har' hammasi bilan kesishadi; 'toq' va 'juft' bir-biri bilan kesishmaydi."""
    return a == "har" or b == "har" or a == b


def same_time(a, b):
    return a["kun"] == b["kun"] and a["juftlik"] == b["juftlik"] and weeks_overlap(a["hafta"], b["hafta"])


def _when(d):
    return f"{KUNLAR[d['kun']]}, {d['juftlik']}-juftlik ({JUFTLIKLAR[d['juftlik']]})"


def _label(d):
    return f"#{d['id']} {d['fan']}" if d.get("id") and d.get("fan") else (d.get("fan") or f"#{d.get('id') or 'yangi'}")


def pair_conflicts(a, b):
    """Ikki dars orasidagi to'qnashuvlar ro'yxati."""
    if not same_time(a, b):
        return []
    found = []
    when = _when(a)
    if a["auditoriya_id"] == b["auditoriya_id"]:
        found.append(("auditoriya", f"Auditoriya {a.get('auditoriya') or a['auditoriya_id']} band: {when} — "
                                    f"{_label(b)} ({b['guruh']})"))
    if a["oqituvchi_id"] == b["oqituvchi_id"]:
        found.append(("oqituvchi", f"O'qituvchi {a.get('oqituvchi') or a['oqituvchi_id']} band: {when} — "
                                   f"{_label(b)} ({b['guruh']})"))
    if a["guruh"].casefold() == b["guruh"].casefold():
        found.append(("guruh", f"{a['guruh']} guruhining shu vaqtda boshqa darsi bor: {when} — {_label(b)}"))
    return found


def capacity_conflict(d):
    if d.get("sigim") and d.get("talabalar_soni") and d["talabalar_soni"] > d["sigim"]:
        return ("sigim", f"{d.get('auditoriya') or d['auditoriya_id']} sig'imi {d['sigim']} o'rin, "
                         f"talabalar soni esa {d['talabalar_soni']}")
    return None


def check(lesson, existing):
    """Yangi (yoki tahrirlanayotgan) darsni mavjud darslar bilan solishtiradi."""
    conflicts = []
    cap = capacity_conflict(lesson)
    if cap:
        conflicts.append({"type": cap[0], "message": cap[1], "with_id": None})
    for e in existing:
        if lesson["id"] is not None and e["id"] == lesson["id"]:
            continue  # o'zi bilan solishtirmaymiz
        for typ, msg in pair_conflicts(lesson, e):
            conflicts.append({"type": typ, "message": msg, "with_id": e["id"]})
    return {"ok": not conflicts, "count": len(conflicts), "conflicts": conflicts}


def scan(lessons):
    """Butun jadvaldagi barcha to'qnashuvlarni topadi.

    Darslar (kun, juftlik) bo'yicha guruhlanadi — faqat bir vaqtdagi darslar juftlab solishtiriladi,
    shuning uchun murakkablik O(n²) emas, amalda O(n + Σ k²) (k — bir slotdagi darslar soni).
    """
    slots = {}
    for d in lessons:
        slots.setdefault((d["kun"], d["juftlik"]), []).append(d)
    conflicts = []
    for (kun, juftlik), items in sorted(slots.items()):
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                a, b = items[i], items[j]
                for typ, msg in pair_conflicts(a, b):
                    conflicts.append({"type": typ, "message": msg, "lesson_ids": [a["id"], b["id"]],
                                      "kun": kun, "juftlik": juftlik})
    for d in lessons:
        cap = capacity_conflict(d)
        if cap:
            conflicts.append({"type": cap[0], "message": f"{_label(d)}: {cap[1]}", "lesson_ids": [d["id"]],
                              "kun": d["kun"], "juftlik": d["juftlik"]})
    by_type = {}
    for c in conflicts:
        by_type[c["type"]] = by_type.get(c["type"], 0) + 1
    return {"ok": not conflicts, "total_lessons": len(lessons), "count": len(conflicts),
            "by_type": by_type, "conflicts": conflicts}
