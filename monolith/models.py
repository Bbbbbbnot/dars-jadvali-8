"""Ma'lumotlar bazasi modellari: 4 ta bog'langan jadval."""
from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy

from toqnashuv import JUFTLIKLAR, KUNLAR

db = SQLAlchemy()

AUDITORIYA_TURLARI = ("ma’ruza", "amaliy", "laboratoriya", "kompyuter")
DARS_TURLARI = ("ma’ruza", "amaliy", "laboratoriya", "seminar")
HAFTA_NOMI = {"har": "har hafta", "toq": "toq haftalar", "juft": "juft haftalar"}


def _now():
    return datetime.now(timezone.utc)


class Fan(db.Model):
    __tablename__ = "fanlar"
    id = db.Column(db.Integer, primary_key=True)
    kodi = db.Column(db.String(20), unique=True, nullable=False)
    nomi = db.Column(db.String(150), nullable=False)
    kredit = db.Column(db.Integer, nullable=False, default=4)
    darslar = db.relationship("Dars", back_populates="fan")

    def to_dict(self):
        return {"id": self.id, "kodi": self.kodi, "nomi": self.nomi, "kredit": self.kredit}


class Oqituvchi(db.Model):
    __tablename__ = "oqituvchilar"
    id = db.Column(db.Integer, primary_key=True)
    familiya = db.Column(db.String(80), nullable=False)
    ism = db.Column(db.String(80), nullable=False)
    kafedra = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True)
    yaratilgan = db.Column(db.DateTime(timezone=True), default=_now)
    darslar = db.relationship("Dars", back_populates="oqituvchi")

    @property
    def toliq_ism(self):
        return f"{self.familiya} {self.ism}"

    def to_dict(self):
        return {"id": self.id, "familiya": self.familiya, "ism": self.ism, "kafedra": self.kafedra,
                "email": self.email}


class Auditoriya(db.Model):
    __tablename__ = "auditoriyalar"
    id = db.Column(db.Integer, primary_key=True)
    nomi = db.Column(db.String(30), unique=True, nullable=False)
    bino = db.Column(db.String(60), nullable=False, default="Asosiy bino")
    sigim = db.Column(db.Integer, nullable=False)
    turi = db.Column(db.String(20), nullable=False, default="amaliy")
    darslar = db.relationship("Dars", back_populates="auditoriya")

    def to_dict(self):
        return {"id": self.id, "nomi": self.nomi, "bino": self.bino, "sigim": self.sigim, "turi": self.turi}


class Dars(db.Model):
    __tablename__ = "darslar"
    id = db.Column(db.Integer, primary_key=True)
    fan_id = db.Column(db.Integer, db.ForeignKey("fanlar.id"), nullable=False, index=True)
    oqituvchi_id = db.Column(db.Integer, db.ForeignKey("oqituvchilar.id"), nullable=False, index=True)
    auditoriya_id = db.Column(db.Integer, db.ForeignKey("auditoriyalar.id"), nullable=False, index=True)
    guruh = db.Column(db.String(20), nullable=False, index=True)
    kun = db.Column(db.Integer, nullable=False)        # 1..6
    juftlik = db.Column(db.Integer, nullable=False)    # 1..6
    hafta = db.Column(db.String(5), nullable=False, default="har")
    dars_turi = db.Column(db.String(20), nullable=False, default="ma’ruza")
    talabalar_soni = db.Column(db.Integer, nullable=False, default=25)

    fan = db.relationship("Fan", back_populates="darslar")
    oqituvchi = db.relationship("Oqituvchi", back_populates="darslar")
    auditoriya = db.relationship("Auditoriya", back_populates="darslar")

    __table_args__ = (db.Index("ix_darslar_vaqt", "kun", "juftlik"),)

    @property
    def kun_nomi(self):
        return KUNLAR.get(self.kun, "?")

    @property
    def vaqt(self):
        return JUFTLIKLAR.get(self.juftlik, "?")

    @property
    def hafta_nomi(self):
        return HAFTA_NOMI.get(self.hafta, self.hafta)

    def lesson(self):
        """To'qnashuv moduli uchun lug'at."""
        return {"id": self.id, "kun": self.kun, "juftlik": self.juftlik, "hafta": self.hafta,
                "oqituvchi_id": self.oqituvchi_id, "auditoriya_id": self.auditoriya_id, "guruh": self.guruh,
                "talabalar_soni": self.talabalar_soni,
                "sigim": self.auditoriya.sigim if self.auditoriya else None,
                "fan": self.fan.nomi if self.fan else None,
                "oqituvchi": self.oqituvchi.toliq_ism if self.oqituvchi else None,
                "auditoriya": self.auditoriya.nomi if self.auditoriya else None}

    def to_dict(self):
        return {"id": self.id, "fan": self.fan.to_dict(), "oqituvchi": self.oqituvchi.to_dict(),
                "auditoriya": self.auditoriya.to_dict(), "guruh": self.guruh, "kun": self.kun,
                "kun_nomi": self.kun_nomi, "juftlik": self.juftlik, "vaqt": self.vaqt, "hafta": self.hafta,
                "dars_turi": self.dars_turi, "talabalar_soni": self.talabalar_soni}
