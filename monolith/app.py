"""Universitet dars jadvali tizimi — monolit Flask ilova (8-variant).

Funksiyalar: fanlar, o'qituvchilar, auditoriyalar, dars jadvali (CRUD), qidirish,
haftalik jadval ko'rinishi, jadval to'qnashuvlarini tekshirish (lokal modul yoki mikroservis), REST API.
"""
import os
import re

from dotenv import load_dotenv
from flask import Flask, abort, flash, jsonify, redirect, render_template, request, url_for
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

import conflict_client
from models import AUDITORIYA_TURLARI, DARS_TURLARI, HAFTA_NOMI, Auditoriya, Dars, Fan, Oqituvchi, db
from toqnashuv import JUFTLIKLAR, KUNLAR, ValidationError

load_dotenv()

FAN_KODI_RE = re.compile(r"^[A-Z]{2,5}-?\d{2,4}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$", re.I)
GURUH_RE = re.compile(r"^[A-Z]{1,6}-\d{2,4}$")


def _db_url():
    url = os.environ.get("DATABASE_URL", "sqlite:///jadval.db")
    # Render/Heroku "postgres://" beradi; drayverni aniq ko'rsatamiz (psycopg 3)
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            url = "postgresql+psycopg://" + url[len(prefix):]
    return url


def create_app(test_config=None):
    app = Flask(__name__)
    app.json.ensure_ascii = False  # API javobida o'zbekcha harflar o'qiladigan bo'lsin
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-faqat-lokal-uchun"),
        SQLALCHEMY_DATABASE_URI=_db_url(),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SQLALCHEMY_ENGINE_OPTIONS={"pool_pre_ping": True},
    )
    if test_config:
        app.config.update(test_config)

    db.init_app(app)
    with app.app_context():
        db.create_all()
        if os.environ.get("SEED_DEMO", "1") == "1" and not app.config.get("TESTING"):
            seed_demo()
        # gunicorn --preload: ulanishlar fork qilingan worker'larga meros bo'lib o'tmasin
        if db.engine.dialect.name != "sqlite":
            db.engine.dispose()

    register_routes(app)
    return app


# ---------------------------------------------------------------- validatsiya
def _int(value, name, errors, minimum, maximum):
    try:
        n = int(str(value).strip())
    except ValueError:
        errors.append(f"{name} butun son bo‘lishi kerak")
        return None
    if not minimum <= n <= maximum:
        errors.append(f"{name} {minimum}..{maximum} oralig‘ida bo‘lishi kerak")
    return n


def _text(form, key, name, errors, lo, hi):
    v = form.get(key, "").strip()
    if not lo <= len(v) <= hi:
        errors.append(f"{name} {lo}..{hi} belgidan iborat bo‘lishi kerak")
    return v


def parse_fan(form):
    errors = []
    data = {"kodi": form.get("kodi", "").strip().upper().replace(" ", ""),
            "nomi": _text(form, "nomi", "Fan nomi", errors, 2, 150)}
    if not FAN_KODI_RE.match(data["kodi"]):
        errors.append("Fan kodi CS101 yoki MAT-201 ko‘rinishida bo‘lishi kerak")
    data["kredit"] = _int(form.get("kredit", ""), "Kredit", errors, 1, 10)
    return data, errors


def parse_oqituvchi(form):
    errors = []
    data = {"familiya": _text(form, "familiya", "Familiya", errors, 2, 80),
            "ism": _text(form, "ism", "Ism", errors, 2, 80),
            "kafedra": _text(form, "kafedra", "Kafedra", errors, 2, 120),
            "email": form.get("email", "").strip().lower() or None}
    if data["email"] and not EMAIL_RE.match(data["email"]):
        errors.append("Email noto‘g‘ri")
    return data, errors


def parse_auditoriya(form):
    errors = []
    data = {"nomi": form.get("nomi", "").strip().upper(),
            "bino": _text(form, "bino", "Bino", errors, 2, 60),
            "turi": form.get("turi", "")}
    if not 1 <= len(data["nomi"]) <= 30:
        errors.append("Auditoriya nomi 1..30 belgidan iborat bo‘lishi kerak")
    data["sigim"] = _int(form.get("sigim", ""), "Sig‘im", errors, 1, 500)
    if data["turi"] not in AUDITORIYA_TURLARI:
        errors.append("Auditoriya turini tanlang")
    return data, errors


def parse_dars(form):
    errors = []
    data = {"guruh": form.get("guruh", "").strip().upper().replace(" ", ""),
            "hafta": form.get("hafta", "har"), "dars_turi": form.get("dars_turi", "")}
    for key, model, name in (("fan_id", Fan, "Fan"), ("oqituvchi_id", Oqituvchi, "O‘qituvchi"),
                             ("auditoriya_id", Auditoriya, "Auditoriya")):
        try:
            obj = db.session.get(model, int(form.get(key) or 0))
        except ValueError:
            obj = None
        if obj is None:
            errors.append(f"{name}ni tanlang")
        else:
            data[key] = obj.id
    if not GURUH_RE.match(data["guruh"]):
        errors.append("Guruh KI-21 ko‘rinishida bo‘lishi kerak")
    data["kun"] = _int(form.get("kun", ""), "Hafta kuni", errors, 1, 6)
    data["juftlik"] = _int(form.get("juftlik", ""), "Juftlik", errors, 1, 6)
    data["talabalar_soni"] = _int(form.get("talabalar_soni", ""), "Talabalar soni", errors, 1, 500)
    if data["hafta"] not in HAFTA_NOMI:
        errors.append("Hafta turi noto‘g‘ri")
    if data["dars_turi"] not in DARS_TURLARI:
        errors.append("Dars turini tanlang")
    return data, errors


# ---------------------------------------------------------------- to'qnashuv
def candidate_lesson(data, dars_id=None):
    aud = db.session.get(Auditoriya, data["auditoriya_id"])
    fan = db.session.get(Fan, data["fan_id"])
    oqt = db.session.get(Oqituvchi, data["oqituvchi_id"])
    return {"id": dars_id, "kun": data["kun"], "juftlik": data["juftlik"], "hafta": data["hafta"],
            "oqituvchi_id": data["oqituvchi_id"], "auditoriya_id": data["auditoriya_id"], "guruh": data["guruh"],
            "talabalar_soni": data["talabalar_soni"], "sigim": aud.sigim, "fan": fan.nomi,
            "oqituvchi": oqt.toliq_ism, "auditoriya": aud.nomi}


# fan/o'qituvchi/auditoriya bitta JOIN bilan yuklanadi (N+1 so'rov muammosining oldi olinadi)
_FULL = (joinedload(Dars.fan), joinedload(Dars.oqituvchi), joinedload(Dars.auditoriya))


def check_dars(data, dars_id=None):
    """Faqat shu vaqtdagi (kun, juftlik) darslar servisga yuboriladi — trafik kamayadi."""
    existing = [d.lesson() for d in Dars.query.options(*_FULL)
                .filter_by(kun=data["kun"], juftlik=data["juftlik"]).all()]
    return conflict_client.check(candidate_lesson(data, dars_id), existing)


def scan_all():
    return conflict_client.scan([d.lesson() for d in Dars.query.options(*_FULL).order_by(Dars.id).all()])


# ---------------------------------------------------------------- demo ma'lumotlar
def seed_demo():
    """Bo'sh bazaga namuna ma'lumotlar (to'qnashuvsiz jadval) qo'shadi."""
    if db.session.query(Fan.id).first():
        return
    f = {k: Fan(kodi=k, nomi=n, kredit=c) for k, n, c in [
        ("CS101", "Dasturlash asoslari", 6), ("CS205", "Ma’lumotlar bazasi", 5), ("CS310", "Bulutli hisoblash", 5),
        ("MAT101", "Oliy matematika", 6), ("CS220", "Kompyuter tarmoqlari", 4), ("ENG101", "Ingliz tili", 4)]}
    t = {k: Oqituvchi(familiya=fa, ism=i, kafedra=ka, email=e) for k, fa, i, ka, e in [
        ("ali", "Aliyev", "Bobur", "Dasturiy injiniring", "b.aliyev@univ.uz"),
        ("kar", "Karimova", "Nodira", "Axborot texnologiyalari", "n.karimova@univ.uz"),
        ("usm", "Usmonov", "Jasur", "Kompyuter tizimlari", "j.usmonov@univ.uz"),
        ("yus", "Yusupova", "Madina", "Oliy matematika", "m.yusupova@univ.uz"),
        ("ras", "Rashidov", "Akmal", "Xorijiy tillar", "a.rashidov@univ.uz")]}
    a = {n: Auditoriya(nomi=n, bino=b, sigim=s, turi=tu) for n, b, s, tu in [
        ("A-101", "A bino", 120, "ma’ruza"), ("A-205", "A bino", 30, "amaliy"), ("B-310", "B bino", 25, "kompyuter"),
        ("B-312", "B bino", 20, "laboratoriya"), ("C-110", "C bino", 35, "amaliy")]}
    db.session.add_all([*f.values(), *t.values(), *a.values()])
    rows = [  # guruh, fan, o'qituvchi, auditoriya, kun, juftlik, tur, talabalar, hafta
        ("KI-21", "CS101", "ali", "A-101", 1, 1, "ma’ruza", 25, "har"),
        ("KI-21", "MAT101", "yus", "A-101", 1, 2, "ma’ruza", 25, "har"),
        ("KI-21", "CS101", "ali", "B-310", 2, 1, "amaliy", 25, "har"),
        ("KI-21", "CS310", "kar", "A-101", 3, 2, "ma’ruza", 25, "har"),
        ("KI-21", "CS310", "kar", "B-312", 3, 3, "laboratoriya", 12, "toq"),
        ("KI-21", "CS310", "kar", "B-312", 3, 3, "laboratoriya", 13, "juft"),
        ("KI-21", "ENG101", "ras", "C-110", 4, 2, "amaliy", 25, "har"),
        ("KI-21", "CS220", "usm", "A-205", 5, 1, "ma’ruza", 25, "har"),
        ("KI-22", "MAT101", "yus", "C-110", 1, 1, "amaliy", 24, "har"),
        ("KI-22", "CS101", "ali", "A-205", 1, 2, "ma’ruza", 24, "har"),
        ("KI-22", "CS205", "usm", "A-101", 2, 2, "ma’ruza", 24, "har"),
        ("KI-22", "CS205", "usm", "B-310", 2, 3, "laboratoriya", 24, "har"),
        ("KI-22", "CS310", "kar", "A-101", 3, 1, "ma’ruza", 24, "har"),
        ("KI-22", "CS220", "usm", "A-205", 4, 2, "amaliy", 24, "har"),
        ("KI-22", "ENG101", "ras", "A-205", 5, 2, "amaliy", 24, "har"),
        ("DI-23", "CS101", "ali", "A-101", 1, 3, "ma’ruza", 28, "har"),
        ("DI-23", "MAT101", "yus", "A-101", 2, 1, "ma’ruza", 28, "har"),
        ("DI-23", "ENG101", "ras", "C-110", 2, 2, "amaliy", 28, "har"),
        ("DI-23", "CS220", "usm", "A-205", 3, 2, "ma’ruza", 28, "har"),
        ("DI-23", "CS101", "ali", "A-205", 4, 1, "amaliy", 28, "har"),
        ("DI-23", "CS310", "kar", "A-101", 5, 1, "ma’ruza", 28, "har"),
        ("DI-23", "CS205", "usm", "C-110", 5, 2, "amaliy", 28, "har"),
    ]
    db.session.add_all([Dars(guruh=g, fan=f[fn], oqituvchi=t[tn], auditoriya=a[an], kun=k, juftlik=j,
                             dars_turi=tu, talabalar_soni=n, hafta=h) for g, fn, tn, an, k, j, tu, n, h in rows])
    db.session.commit()


# ---------------------------------------------------------------- marshrutlar
def register_routes(app):

    @app.context_processor
    def inject_globals():
        return {"conflict_mode": conflict_client.mode(), "KUNLAR": KUNLAR, "JUFTLIKLAR": JUFTLIKLAR,
                "HAFTA_NOMI": HAFTA_NOMI}

    def _get_or_404(model, obj_id):
        obj = db.session.get(model, obj_id)
        if obj is None:
            abort(404)
        return obj

    def _guruhlar():
        return [g for (g,) in db.session.query(Dars.guruh).distinct().order_by(Dars.guruh)]

    def _save_simple(obj, data, errors, template, ctx_name, ok_msg, dup_msg, list_endpoint):
        """Fan / o'qituvchi / auditoriya formalarining umumiy saqlash mantiqi."""
        if not errors:
            for k, v in data.items():
                setattr(obj, k, v)
            db.session.add(obj)
            try:
                db.session.commit()
                flash(ok_msg, "ok")
                return redirect(url_for(list_endpoint))
            except IntegrityError:
                db.session.rollback()
                errors.append(dup_msg)
        for e in errors:
            flash(e, "error")
        return render_template(template, v=data, **{ctx_name: obj}), 400

    def _delete_if_unused(obj, list_endpoint, ok_msg):
        if obj.darslar:
            flash(f"Bu yozuvga {len(obj.darslar)} ta dars bog‘langan — avval darslarni o‘chiring", "error")
        else:
            db.session.delete(obj)
            db.session.commit()
            flash(ok_msg, "ok")
        return redirect(url_for(list_endpoint))

    # ---- Bosh sahifa
    @app.get("/")
    def index():
        stats = {"fanlar": db.session.query(func.count(Fan.id)).scalar(),
                 "oqituvchilar": db.session.query(func.count(Oqituvchi.id)).scalar(),
                 "auditoriyalar": db.session.query(func.count(Auditoriya.id)).scalar(),
                 "darslar": db.session.query(func.count(Dars.id)).scalar()}
        try:
            scan = scan_all()
        except conflict_client.ConflictServiceError as exc:
            scan = None
            flash(str(exc), "error")
        return render_template("index.html", stats=stats, guruhlar=_guruhlar(), scan=scan)

    # ---- Fanlar CRUD
    @app.get("/fanlar")
    def fanlar():
        q = request.args.get("q", "").strip()
        query = Fan.query
        if q:
            like = f"%{q}%"
            query = query.filter(or_(Fan.nomi.ilike(like), Fan.kodi.ilike(like)))
        return render_template("fanlar.html", fanlar=query.order_by(Fan.kodi).all(), q=q)

    @app.route("/fanlar/yangi", methods=["GET", "POST"])
    @app.route("/fanlar/<int:fan_id>/tahrirlash", methods=["GET", "POST"])
    def fan_form(fan_id=None):
        fan = _get_or_404(Fan, fan_id) if fan_id else Fan()
        if request.method == "POST":
            data, errors = parse_fan(request.form)
            return _save_simple(fan, data, errors, "fan_form.html", "fan", "Fan saqlandi",
                                "Bunday kodli fan mavjud", "fanlar")
        return render_template("fan_form.html", v=fan, fan=fan)

    @app.post("/fanlar/<int:fan_id>/ochirish")
    def fan_ochir(fan_id):
        return _delete_if_unused(_get_or_404(Fan, fan_id), "fanlar", "Fan o‘chirildi")

    # ---- O'qituvchilar CRUD
    @app.get("/oqituvchilar")
    def oqituvchilar():
        q = request.args.get("q", "").strip()
        query = Oqituvchi.query
        if q:
            like = f"%{q}%"
            query = query.filter(or_(Oqituvchi.familiya.ilike(like), Oqituvchi.ism.ilike(like),
                                     Oqituvchi.kafedra.ilike(like), Oqituvchi.email.ilike(like)))
        return render_template("oqituvchilar.html", oqituvchilar=query.order_by(Oqituvchi.familiya).all(), q=q)

    @app.route("/oqituvchilar/yangi", methods=["GET", "POST"])
    @app.route("/oqituvchilar/<int:oqt_id>/tahrirlash", methods=["GET", "POST"])
    def oqituvchi_form(oqt_id=None):
        oqt = _get_or_404(Oqituvchi, oqt_id) if oqt_id else Oqituvchi()
        if request.method == "POST":
            data, errors = parse_oqituvchi(request.form)
            return _save_simple(oqt, data, errors, "oqituvchi_form.html", "oqt", "O‘qituvchi saqlandi",
                                "Bu email bilan o‘qituvchi mavjud", "oqituvchilar")
        return render_template("oqituvchi_form.html", v=oqt, oqt=oqt)

    @app.post("/oqituvchilar/<int:oqt_id>/ochirish")
    def oqituvchi_ochir(oqt_id):
        return _delete_if_unused(_get_or_404(Oqituvchi, oqt_id), "oqituvchilar", "O‘qituvchi o‘chirildi")

    # ---- Auditoriyalar CRUD
    @app.get("/auditoriyalar")
    def auditoriyalar():
        q = request.args.get("q", "").strip()
        query = Auditoriya.query
        if q:
            like = f"%{q}%"
            query = query.filter(or_(Auditoriya.nomi.ilike(like), Auditoriya.bino.ilike(like),
                                     Auditoriya.turi.ilike(like)))
        return render_template("auditoriyalar.html", auditoriyalar=query.order_by(Auditoriya.nomi).all(), q=q)

    @app.route("/auditoriyalar/yangi", methods=["GET", "POST"])
    @app.route("/auditoriyalar/<int:aud_id>/tahrirlash", methods=["GET", "POST"])
    def auditoriya_form(aud_id=None):
        aud = _get_or_404(Auditoriya, aud_id) if aud_id else Auditoriya()
        if request.method == "POST":
            data, errors = parse_auditoriya(request.form)
            return _save_simple(aud, data, errors, "auditoriya_form.html", "aud", "Auditoriya saqlandi",
                                "Bunday nomli auditoriya mavjud", "auditoriyalar")
        return render_template("auditoriya_form.html", v=aud, aud=aud, turlar=AUDITORIYA_TURLARI)

    @app.post("/auditoriyalar/<int:aud_id>/ochirish")
    def auditoriya_ochir(aud_id):
        return _delete_if_unused(_get_or_404(Auditoriya, aud_id), "auditoriyalar", "Auditoriya o‘chirildi")

    # ---- Darslar CRUD
    @app.get("/darslar")
    def darslar():
        q = request.args.get("q", "").strip()
        kun = request.args.get("kun", type=int)
        guruh = request.args.get("guruh", "")
        query = Dars.query.join(Fan).join(Oqituvchi).join(Auditoriya)
        if q:
            like = f"%{q}%"
            query = query.filter(or_(Fan.nomi.ilike(like), Fan.kodi.ilike(like), Oqituvchi.familiya.ilike(like),
                                     Auditoriya.nomi.ilike(like), Dars.guruh.ilike(like)))
        if kun:
            query = query.filter(Dars.kun == kun)
        if guruh:
            query = query.filter(Dars.guruh == guruh)
        items = query.order_by(Dars.kun, Dars.juftlik, Dars.guruh).all()
        return render_template("darslar.html", darslar=items, q=q, kun=kun, guruh=guruh, guruhlar=_guruhlar())

    @app.route("/darslar/yangi", methods=["GET", "POST"])
    @app.route("/darslar/<int:dars_id>/tahrirlash", methods=["GET", "POST"])
    def dars_form(dars_id=None):
        dars = _get_or_404(Dars, dars_id) if dars_id else Dars()
        ctx = {"dars": dars, "fanlar": Fan.query.order_by(Fan.nomi).all(),
               "oqituvchilar": Oqituvchi.query.order_by(Oqituvchi.familiya).all(),
               "auditoriyalar": Auditoriya.query.order_by(Auditoriya.nomi).all(),
               "dars_turlari": DARS_TURLARI}
        if request.method == "POST":
            data, errors = parse_dars(request.form)
            result = None
            if not errors:
                try:
                    result = check_dars(data, dars.id)
                except (ValidationError, conflict_client.ConflictServiceError) as exc:
                    errors.append(str(exc))
            force = request.form.get("majburan") == "on"
            if not errors and (result["ok"] or force):
                for k, v in data.items():
                    setattr(dars, k, v)
                db.session.add(dars)
                db.session.commit()
                if result["ok"]:
                    flash(f"Dars saqlandi — to‘qnashuv yo‘q (tekshiruv: {result['source']}, "
                          f"{result['elapsed_ms']} ms)", "ok")
                else:
                    flash(f"Dars to‘qnashuv bilan majburan saqlandi ({result['count']} ta)", "error")
                return redirect(url_for("jadval", guruh=dars.guruh))
            for e in errors:
                flash(e, "error")
            status = 400 if errors else 409
            return render_template("dars_form.html", v=request.form, result=result, **ctx), status
        v = {"fan_id": dars.fan_id, "oqituvchi_id": dars.oqituvchi_id, "auditoriya_id": dars.auditoriya_id,
             "guruh": dars.guruh or request.args.get("guruh", ""), "kun": dars.kun or request.args.get("kun", 1),
             "juftlik": dars.juftlik or request.args.get("juftlik", 1), "hafta": dars.hafta or "har",
             "dars_turi": dars.dars_turi or "ma’ruza", "talabalar_soni": dars.talabalar_soni or 25}
        return render_template("dars_form.html", v=v, result=None, **ctx)

    @app.post("/darslar/<int:dars_id>/ochirish")
    def dars_ochir(dars_id):
        dars = _get_or_404(Dars, dars_id)
        guruh = dars.guruh
        db.session.delete(dars)
        db.session.commit()
        flash("Dars o‘chirildi", "ok")
        return redirect(url_for("jadval", guruh=guruh))

    # ---- Haftalik jadval
    @app.get("/jadval")
    def jadval():
        guruhlar = _guruhlar()
        guruh = request.args.get("guruh", "")
        oqt_id = request.args.get("oqituvchi", type=int)
        aud_id = request.args.get("auditoriya", type=int)
        query = Dars.query
        title = "Barcha darslar"
        if oqt_id:
            query = query.filter(Dars.oqituvchi_id == oqt_id)
            title = f"O‘qituvchi: {_get_or_404(Oqituvchi, oqt_id).toliq_ism}"
        elif aud_id:
            query = query.filter(Dars.auditoriya_id == aud_id)
            title = f"Auditoriya: {_get_or_404(Auditoriya, aud_id).nomi}"
        else:
            guruh = guruh or (guruhlar[0] if guruhlar else "")
            query = query.filter(Dars.guruh == guruh)
            title = f"Guruh: {guruh}"
        grid = {}
        for d in query.all():
            grid.setdefault((d.juftlik, d.kun), []).append(d)
        try:
            scan = scan_all()
            bad = {i for c in scan["conflicts"] for i in c["lesson_ids"]}
        except conflict_client.ConflictServiceError as exc:
            scan, bad = None, set()
            flash(str(exc), "error")
        return render_template("jadval.html", grid=grid, title=title, guruh=guruh, guruhlar=guruhlar,
                               oqt_id=oqt_id, aud_id=aud_id, bad=bad, scan=scan,
                               oqituvchilar=Oqituvchi.query.order_by(Oqituvchi.familiya).all(),
                               auditoriyalar=Auditoriya.query.order_by(Auditoriya.nomi).all())

    # ---- To'qnashuvlar hisoboti
    @app.get("/toqnashuvlar")
    def toqnashuvlar():
        try:
            scan = scan_all()
        except conflict_client.ConflictServiceError as exc:
            flash(str(exc), "error")
            scan = None
        return render_template("toqnashuvlar.html", scan=scan)

    # ---- REST API
    @app.get("/health")
    def health():
        db.session.execute(db.select(1))
        return {"status": "ok", "service": "monolith", "conflict_mode": conflict_client.mode()}

    @app.get("/api/fanlar")
    def api_fanlar():
        return jsonify([x.to_dict() for x in Fan.query.order_by(Fan.id)])

    @app.get("/api/oqituvchilar")
    def api_oqituvchilar():
        return jsonify([x.to_dict() for x in Oqituvchi.query.order_by(Oqituvchi.id)])

    @app.get("/api/auditoriyalar")
    def api_auditoriyalar():
        return jsonify([x.to_dict() for x in Auditoriya.query.order_by(Auditoriya.id)])

    @app.get("/api/darslar")
    def api_darslar():
        query = Dars.query
        if request.args.get("guruh"):
            query = query.filter(Dars.guruh == request.args["guruh"].upper())
        return jsonify([d.to_dict() for d in query.order_by(Dars.kun, Dars.juftlik)])

    @app.get("/api/darslar/<int:dars_id>")
    def api_dars(dars_id):
        return _get_or_404(Dars, dars_id).to_dict()

    @app.get("/api/toqnashuvlar")
    def api_toqnashuvlar():
        try:
            return scan_all()
        except conflict_client.ConflictServiceError as exc:
            return {"error": str(exc)}, 503

    @app.post("/api/darslar/tekshirish")
    def api_tekshirish():
        """Darsni saqlamasdan oldin to'qnashuvga tekshirish (JSON)."""
        body = request.get_json(silent=True) or {}
        data, errors = parse_dars({k: str(v) for k, v in body.items()})
        dars_id = body.get("id")
        if dars_id is not None and not str(dars_id).isdigit():
            errors.append("id butun son bo‘lishi kerak")
        if errors:
            return {"error": "; ".join(errors)}, 400
        try:
            return check_dars(data, int(dars_id) if dars_id is not None else None)
        except ValidationError as exc:
            return {"error": str(exc)}, 400
        except conflict_client.ConflictServiceError as exc:
            return {"error": str(exc)}, 503

    @app.errorhandler(404)
    def not_found(_e):
        if request.path.startswith("/api/"):
            return {"error": "Topilmadi"}, 404
        return render_template("404.html"), 404


if __name__ == "__main__":
    create_app().run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=os.environ.get("FLASK_DEBUG") == "1")
