"""İki aşamalı tarama (arka planda çalışır, ilerleme bildirir).
Aşama 1: tüm evrenin günlük verisi (paralel) -> veri/likidite elemesi, en likit MAKS_DETAY hisse seçilir.
Aşama 2: seçilenlerin 15 dk verisiyle tam strateji analizi."""
import os
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
import indicators as ind
import strategy
from config import CFG, evren_yukle, ENDEKS_SEMBOL
from data import YahooKaynak, CsvKaynak, durum_hesapla, TR

INTERVAL = os.environ.get("BOT_INTERVAL", "15m")     # "15m" gün içi (~15 dk gecikmeli) veya "1d"
RANGE = {"1d": "1y", "15m": "30d", "60m": "90d"}.get(INTERVAL, "1y")
MAKS_DETAY = int(os.environ.get("BOT_MAKS_DETAY", "120"))
ISCI = int(os.environ.get("BOT_ISCI", "8"))

JOB = {"durum": "bosta", "asama": "", "toplam": 0, "tamam": 0, "sonuc": None, "hata": None}
_KILIT = threading.Lock()
_KAYNAK = None


def kaynak_olustur():
    global _KAYNAK
    k = os.environ.get("BOT_KAYNAK", "yahoo")
    if k.startswith("csv:"):
        return CsvKaynak(k[4:])
    if _KAYNAK is None:           # önbellek taramalar arasında korunsun
        _KAYNAK = YahooKaynak()
    return _KAYNAK


def endeks_yonu(kaynak) -> tuple[bool | None, str]:
    try:
        e = kaynak.bars(ENDEKS_SEMBOL, INTERVAL, RANGE)
    except Exception as ex:
        return None, f"BIST 100 verisi alınamadı ({type(ex).__name__})"
    if len(e) < 30:
        return None, "BIST 100 verisi yetersiz"
    ema21 = ind.ema(e.close, 21).iloc[-1]
    ok = bool(e.close.iloc[-1] > ema21)
    return ok, f"BIST 100 {'EMA21 üzerinde (güçlü)' if ok else 'EMA21 altında (zayıf)'}: {e.close.iloc[-1]:.0f}"


def _paralel(fonk, ogeler, asama, ilerleme):
    """fonk(oge) -> (oge, sonuc|None, hata|None). İlerlemeyi bildirir."""
    sonuc, hatalar, tamam = {}, {}, 0
    if ilerleme:
        ilerleme(asama, 0, len(ogeler))
    with ThreadPoolExecutor(max_workers=ISCI) as ex:
        isler = {ex.submit(fonk, o): o for o in ogeler}
        for f in as_completed(isler):
            o = isler[f]
            try:
                sonuc[o] = f.result()
            except Exception as e:
                hatalar[o] = f"{type(e).__name__}: {e}"
            tamam += 1
            if ilerleme and (tamam % 5 == 0 or tamam == len(ogeler)):
                ilerleme(asama, tamam, len(ogeler))
    return sonuc, hatalar


def tara(evren: dict | None = None, ilerleme=None) -> dict:
    evren = evren or evren_yukle()
    kaynak = kaynak_olustur()
    intraday = INTERVAL != "1d"
    ok, ok_not = endeks_yonu(kaynak)

    # ---- Aşama 1: günlük veri, likidite elemesi
    gun_range = "1y" if not intraday else "3mo"
    gunluk, hata1 = _paralel(lambda s: kaynak.bars(s, "1d", gun_range), list(evren),
                             "Aşama 1/2: günlük veri ve likidite elemesi", ilerleme)
    adaylar, yetersiz, az_likit = [], 0, 0
    for s, gd in gunluk.items():
        if gd is None or len(gd) < 30:
            yetersiz += 1
            continue
        ciro = float((gd.close * gd.volume).tail(20).mean())
        if ciro < CFG.min_gunluk_ciro_tl:
            az_likit += 1
            continue
        adaylar.append((s, ciro))
    adaylar.sort(key=lambda x: -x[1])
    secilen = adaylar[:MAKS_DETAY]

    # ---- Aşama 2: tam analiz
    def analiz(item):
        s, ciro = item
        gd = gunluk[s]
        df = kaynak.bars(s, INTERVAL, RANGE) if intraday else gd
        durum = durum_hesapla(kaynak.ad, df, CFG.gecikme_uyari_dk if intraday else 60 * 24 * 5)
        d = ind.add_all(df, intraday)
        if intraday:
            onceki_g = gd[gd.index.date < df.index[-1].date()]
            onceki = float(onceki_g.close.iloc[-1]) if len(onceki_g) else None
        else:
            onceki = float(df.close.iloc[-2]) if len(df) > 1 else None
        r = strategy.degerlendir(s, evren[s], d, CFG, durum, bool(ok) if ok is not None else False, ciro, onceki)
        if ok is None:
            r["riskler"].append("Endeks yönü bilinmiyor: sinyal verilmez")
            if r["sinyal"] == "AL":
                r["sinyal"] = "BEKLE"
        return r

    analizler, hata2 = _paralel(analiz, secilen, "Aşama 2/2: detaylı strateji analizi", ilerleme)
    sonuclar = list(analizler.values())
    sira = {"AL": 0, "BEKLE": 1, "İŞLEM YAPMA": 2}
    sonuclar.sort(key=lambda r: (sira[r["sinyal"]], -r["puan"]))
    hatalar = [f"{s}: {m}" for s, m in {**hata1, **{k[0]: v for k, v in hata2.items()}}.items()]
    return {"zaman": datetime.now(TR).strftime("%d.%m.%Y %H:%M:%S"), "kaynak": kaynak.ad, "interval": INTERVAL,
            "endeks_notu": ok_not, "endeks_ok": ok, "sonuclar": sonuclar, "hatalar": hatalar,
            "al_sayisi": sum(r["sinyal"] == "AL" for r in sonuclar), "bekle_sayisi": sum(r["sinyal"] == "BEKLE" for r in sonuclar),
            "ozet": {"evren": len(evren), "veri_alinan": len(gunluk) - yetersiz, "veri_hatasi": len(hata1) + yetersiz,
                     "az_likit": az_likit, "likit": len(adaylar), "detay": len(secilen), "detay_siniri": MAKS_DETAY}}


def baslat() -> bool:
    with _KILIT:
        if JOB["durum"] == "calisiyor":
            return False
        JOB.update(durum="calisiyor", asama="Hazırlanıyor", toplam=0, tamam=0, hata=None)

    def ilerleme(asama, tamam, toplam):
        JOB.update(asama=asama, tamam=tamam, toplam=toplam)

    def is_():
        try:
            sonuc = tara(ilerleme=ilerleme)
            JOB.update(sonuc=sonuc, durum="bitti")
        except Exception as e:
            JOB.update(durum="hata", hata=f"{type(e).__name__}: {e}")

    threading.Thread(target=is_, daemon=True).start()
    return True
