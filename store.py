"""Paper trading deposu (SQLite). Gerçek emir YOKTUR."""
import sqlite3, os
from datetime import datetime
from config import CFG
from data import TR
from risk import pozisyon_adedi

DB = os.environ.get("BOT_DB", os.path.join(os.path.dirname(__file__), "paper.db"))


def _c():
    c = sqlite3.connect(DB); c.row_factory = sqlite3.Row
    c.execute("""CREATE TABLE IF NOT EXISTS islem(id INTEGER PRIMARY KEY, hisse TEXT, acilis TEXT, giris REAL, stop REAL,
                 hedef1 REAL, hedef2 REAL, adet INTEGER, durum TEXT DEFAULT 'ACIK', kapanis TEXT, cikis REAL, pnl REAL)""")
    return c


def ac(r: dict) -> int:
    adet = pozisyon_adedi(CFG, CFG.sermaye, r["giris"], r["stop"])
    if adet < 1:
        raise ValueError("Pozisyon boyutu 0 (stop çok geniş veya sermaye yetersiz)")
    with _c() as c:
        if c.execute("SELECT 1 FROM islem WHERE hisse=? AND durum='ACIK'", (r["hisse"],)).fetchone():
            raise ValueError(f"{r['hisse']} için zaten açık sanal işlem var")
        cur = c.execute("INSERT INTO islem(hisse,acilis,giris,stop,hedef1,hedef2,adet) VALUES(?,?,?,?,?,?,?)",
                        (r["hisse"], datetime.now(TR).isoformat(timespec="seconds"), r["giris"], r["stop"], r["hedef1"], r["hedef2"], adet))
        return cur.lastrowid


def kapat(id_: int, cikis: float):
    with _c() as c:
        x = c.execute("SELECT * FROM islem WHERE id=? AND durum='ACIK'", (id_,)).fetchone()
        if not x:
            raise ValueError("Açık işlem bulunamadı")
        maliyet = (x["giris"] + cikis) * x["adet"] * (CFG.komisyon + CFG.kayma)
        pnl = (cikis - x["giris"]) * x["adet"] - maliyet
        c.execute("UPDATE islem SET durum='KAPALI',kapanis=?,cikis=?,pnl=? WHERE id=?",
                  (datetime.now(TR).isoformat(timespec="seconds"), cikis, pnl, id_))


def acik():
    with _c() as c:
        return [dict(r) for r in c.execute("SELECT * FROM islem WHERE durum='ACIK' ORDER BY id DESC")]


def kapali():
    with _c() as c:
        return [dict(r) for r in c.execute("SELECT * FROM islem WHERE durum='KAPALI' ORDER BY id DESC")]


def performans():
    k = kapali()
    bugun = datetime.now(TR).date().isoformat()
    gun = [x for x in k if (x["kapanis"] or "").startswith(bugun)]
    kz = [x["pnl"] for x in k]
    kaz = [p for p in kz if p > 0]; kay = [p for p in kz if p <= 0]
    return {"bugun_pnl": round(sum(x["pnl"] for x in gun), 2), "bugun_islem": len(gun),
            "toplam_pnl": round(sum(kz), 2), "toplam_islem": len(kz),
            "kazanma": round(100 * len(kaz) / len(kz), 1) if kz else None,
            "pf": round(sum(kaz) / abs(sum(kay)), 2) if kay and sum(kay) else None,
            "ardisik_kayip": next((i for i, x in enumerate(k) if x["pnl"] > 0), len(k)),
            "yeterli_ornek": len(kz) >= 100}
