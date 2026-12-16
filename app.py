import os, threading
from flask import Flask, jsonify, render_template, request
import scanner, store
from config import CFG, EVREN

_dir = os.path.dirname(os.path.abspath(__file__))
app = Flask(__name__, template_folder="templates" if os.path.isdir(os.path.join(_dir, "templates")) else ".")
_son, _kilit = {}, threading.Lock()
TEST_MODU = os.environ.get("BOT_TEST") == "1"


@app.get("/")
def index():
    return render_template("index.html", test_modu=TEST_MODU, interval=scanner.INTERVAL)


@app.post("/api/tara")
def tara():
    return jsonify({"basladi": scanner.baslat()})


@app.get("/api/durum")
def durum():
    j = scanner.JOB
    return jsonify({"durum": j["durum"], "asama": j["asama"], "tamam": j["tamam"], "toplam": j["toplam"],
                    "hata": j["hata"], "sonuc": j["sonuc"] if j["durum"] == "bitti" else None})


@app.get("/api/acik")
def acik():
    return jsonify({"acik": store.acik(), "ayar": {"sermaye": CFG.sermaye}})


@app.post("/api/paper/ac")
def paper_ac():
    h = (request.json or {}).get("hisse")
    r = next((x for x in (scanner.JOB["sonuc"] or {}).get("sonuclar", []) if x["hisse"] == h and x["sinyal"] == "AL"), None)
    if not r:
        return jsonify({"hata": "Bu hisse için güncel bir AL sinyali yok. Önce tarama yapın."}), 400
    try:
        return jsonify({"id": store.ac(r)})
    except ValueError as e:
        return jsonify({"hata": str(e)}), 400


@app.post("/api/paper/kapat")
def paper_kapat():
    j = request.json or {}
    try:
        store.kapat(int(j["id"]), float(j["cikis"]))
        return jsonify({"ok": True})
    except (ValueError, KeyError) as e:
        return jsonify({"hata": str(e)}), 400


@app.get("/api/performans")
def perf():
    return jsonify({"perf": store.performans(), "kapali": store.kapali()[:20]})


@app.get("/api/risk")
def risk_():
    p = store.performans()
    return jsonify({"ayar": {"sermaye": CFG.sermaye, "islem_basi_risk_pct": CFG.islem_basi_risk * 100,
                             "gunluk_limit_pct": CFG.gunluk_maks_zarar * 100, "ust_uste": CFG.ust_uste_kayip_limiti,
                             "maks_pozisyon_pct": CFG.maks_pozisyon_orani * 100, "min_rr": CFG.min_rr,
                             "komisyon_pct": CFG.komisyon * 100, "kayma_pct": CFG.kayma * 100,
                             "tur_maliyet_pct": 2 * (CFG.komisyon + CFG.kayma) * 100},
                    "durum": {"bugun_pnl": p["bugun_pnl"], "limit_tl": -CFG.gunluk_maks_zarar * CFG.sermaye,
                              "limit_asildi": p["bugun_pnl"] <= -CFG.gunluk_maks_zarar * CFG.sermaye,
                              "ardisik_kayip": p["ardisik_kayip"], "ardisik_asildi": p["ardisik_kayip"] >= CFG.ust_uste_kayip_limiti},
                    "acik_sayisi": len(store.acik())})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))
