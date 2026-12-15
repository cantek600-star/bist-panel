"""Tarama: tüm evreni çeker, endeks yönünü belirler, sinyalleri üretir ve sıralar."""
import os
from datetime import datetime
import pandas as pd
import indicators as ind
import strategy
from config import CFG, EVREN, ENDEKS_SEMBOL
from data import YahooKaynak, CsvKaynak, durum_hesapla, TR

INTERVAL = os.environ.get("BOT_INTERVAL", "15m")     # 15m gün içi (gayriresmi veri, ~15 dk gecikmeli); "1d" günlük
RANGE = {"1d": "1y", "15m": "30d", "60m": "90d"}.get(INTERVAL, "1y")


def kaynak_olustur():
    k = os.environ.get("BOT_KAYNAK", "yahoo")
    return CsvKaynak(k[4:]) if k.startswith("csv:") else YahooKaynak()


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


def tara(evren: dict | None = None) -> dict:
    evren = evren or EVREN
    kaynak = kaynak_olustur()
    intraday = INTERVAL != "1d"
    ok, ok_not = endeks_yonu(kaynak)
    sonuclar, hatalar = [], []
    for s, ad in evren.items():
        try:
            df = kaynak.bars(s, INTERVAL, RANGE)
            durum = durum_hesapla(kaynak.ad, df, CFG.gecikme_uyari_dk if intraday else 60 * 24 * 5)
            d = ind.add_all(df, intraday)
            if intraday:   # likidite ve tavan/taban için günlük barlar
                gd = kaynak.bars(s, "1d", "3mo")
                ciro = float((gd.close * gd.volume).tail(20).mean())
                bugun = df.index[-1].date()
                onceki_g = gd[gd.index.date < bugun]
                onceki = float(onceki_g.close.iloc[-1]) if len(onceki_g) else None
            else:
                ciro = float((df.close * df.volume).tail(20).mean())
                onceki = float(df.close.iloc[-2]) if len(df) > 1 else None
            r = strategy.degerlendir(s, ad, d, CFG, durum, bool(ok) if ok is not None else False, ciro, onceki)
            if ok is None:
                r["riskler"].append("Endeks yönü bilinmiyor: sinyal verilmez")
                if r["sinyal"] == "AL":
                    r["sinyal"] = "BEKLE"
            sonuclar.append(r)
        except Exception as ex:
            hatalar.append(f"{s}: {type(ex).__name__}: {ex}")
    sira = {"AL": 0, "BEKLE": 1, "İŞLEM YAPMA": 2}
    sonuclar.sort(key=lambda r: (sira[r["sinyal"]], -r["puan"]))
    return {"zaman": datetime.now(TR).strftime("%d.%m.%Y %H:%M:%S"), "kaynak": kaynak.ad, "interval": INTERVAL,
            "endeks_notu": ok_not, "endeks_ok": ok, "sonuclar": sonuclar, "hatalar": hatalar,
            "al_sayisi": sum(r["sinyal"] == "AL" for r in sonuclar), "taranan": len(sonuclar)}
