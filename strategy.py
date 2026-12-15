"""Strateji: trend filtresi + (A) hacim destekli kırılım veya (B) EMA21'e geri çekilme.
Kurallar sabittir (veriye göre optimize edilmedi). Sinyal bar KAPANIŞINDA üretilir; giriş sonraki bardadır."""
import numpy as np
import pandas as pd
from config import Config
from risk import net_rr, tavan_taban_yakin


def kosullar(d: pd.DataFrame, cfg: Config) -> pd.DataFrame:
    """Vektörel koşul sütunları (her satır yalnızca o ana kadarki bilgiyi kullanır)."""
    k = pd.DataFrame(index=d.index)
    k["trend"] = (d.ema9 > d.ema21) & (d.ema21 > d.ema50) & (d.close > d.ema50)
    k["kirilim"] = (d.close > d.hh20) & (d.volume > cfg.hacim_carpani * d.vol_avg)
    k["geri_cekilme"] = (d.low <= d.ema21 * 1.002) & (d.close > d.ema21) & (d.close > d.open) & (d.rsi.between(40, 60))
    k["rsi_ok"] = d.rsi.between(50, 75) | k["geri_cekilme"]
    k["macd_ok"] = d.macd_hist > 0
    vw = d.vwap.fillna(d.close - 1)  # günlükte VWAP yok -> koşul geçer
    k["vwap_ok"] = (d.close > vw) | d.vwap.isna()
    k["setup"] = np.where(k.kirilim, "KIRILIM", np.where(k.geri_cekilme, "GERİ ÇEKİLME", ""))
    k["ham_sinyal"] = k.trend & (k.kirilim | k.geri_cekilme) & k.rsi_ok & k.macd_ok & k.vwap_ok & d.atr.notna() & d.vol_avg.notna()
    return k


def plan(d: pd.DataFrame, i: int, cfg: Config) -> dict | None:
    """i. barda sinyal varsa giriş/stop/hedef planı."""
    r = d.iloc[i]
    giris = float(r.close)
    stop_atr = giris - cfg.atr_stop_carpani * float(r.atr)
    # Kırılımda stop, kırılan seviyenin altına da bağlanır; hangisi yakınsa (daha sıkı) o, ama en az 0,5 ATR
    ek = float(r.hh20) - 0.25 * float(r.atr) if r.close > r.hh20 else stop_atr
    stop = max(stop_atr, ek) if (giris - max(stop_atr, ek)) >= 0.5 * float(r.atr) else stop_atr
    risk = giris - stop
    if risk <= 0:
        return None
    return {"giris": giris, "stop": stop, "hedef1": giris + cfg.hedef1_r * risk,
            "hedef2": giris + cfg.hedef2_r * risk, "risk": risk}


def puan(d: pd.DataFrame, k: pd.DataFrame, i: int, endeks_ok: bool) -> int:
    r, c = d.iloc[i], k.iloc[i]
    p = 0
    p += 25 if c.trend else 0
    p += 20 if c.kirilim else (12 if c.geri_cekilme else 0)
    hv = r.volume / r.vol_avg if r.vol_avg else 0
    p += int(min(15, max(0, (hv - 1) * 10)))            # hacim gücü
    p += 10 if c.macd_ok else 0
    p += 10 if 50 <= r.rsi <= 70 else (5 if r.rsi < 50 else 0)
    p += 10 if endeks_ok else 0
    p += 10 if (c.vwap_ok and not np.isnan(r.vwap)) else 0
    return int(min(100, p))


def degerlendir(sembol: str, ad: str, d: pd.DataFrame, cfg: Config, durum, endeks_ok: bool,
                gunluk_ciro_tl: float | None, onceki_gun_kapanis: float | None) -> dict:
    """Son KAPANMIŞ bar için karar üretir."""
    out = {"hisse": sembol, "ad": ad, "sinyal": "İŞLEM YAPMA", "puan": 0, "gerekce": [], "riskler": [],
           "veri_durumu": durum.etiket, "veri_saati": durum.son_bar.strftime("%d.%m.%Y %H:%M") if durum.son_bar else "-"}
    if not durum.guvenilir:
        out["riskler"].append("Veri güvenilir değil: sinyal üretilmedi")
        return out
    if len(d) < 60:
        out["riskler"].append("Yetersiz geçmiş veri (<60 bar)")
        return out
    i = len(d) - 1
    k = kosullar(d, cfg)
    r = d.iloc[i]
    out["fiyat"] = round(float(r.close), 2)
    if gunluk_ciro_tl is not None and gunluk_ciro_tl < cfg.min_gunluk_ciro_tl:
        out["riskler"].append(f"Düşük likidite (ort. günlük ciro {gunluk_ciro_tl/1e6:.1f} mn TL)")
        return out
    if onceki_gun_kapanis and tavan_taban_yakin(cfg, float(r.close), onceki_gun_kapanis):
        out["riskler"].append("Tavan/taban sınırına yakın: işlem yok")
        return out
    c = k.iloc[i]
    out["puan"] = puan(d, k, i, endeks_ok)
    if c.trend:
        out["gerekce"].append("Trend yukarı (EMA9>EMA21>EMA50, fiyat>EMA50)")
    if not endeks_ok:
        out["riskler"].append("BIST 100 zayıf (EMA21 altında): işlem açılmaz")
    if c.ham_sinyal and endeks_ok:
        p = plan(d, i, cfg)
        if p:
            rr = net_rr(cfg, p["giris"], p["stop"], p["hedef1"])
            if rr < cfg.min_rr * 0.75:   # maliyetler sonrası R/G çok düştüyse
                out["riskler"].append(f"Maliyet sonrası risk/getiri yetersiz ({rr:.2f})")
                out["sinyal"] = "BEKLE"
            elif out["puan"] < cfg.min_puan:
                out["sinyal"] = "BEKLE"
                out["riskler"].append(f"Puan düşük ({out['puan']}<{cfg.min_puan})")
            else:
                out["sinyal"] = "AL"
            out.update({"setup": c.setup, "giris": round(p["giris"], 2), "stop": round(p["stop"], 2),
                        "hedef1": round(p["hedef1"], 2), "hedef2": round(p["hedef2"], 2),
                        "rr": f"1:{(p['hedef1']-p['giris'])/p['risk']:.1f} (maliyet sonrası 1:{rr:.2f})",
                        "gecerlilik": f"Sonraki barda {p['giris']:.2f} civarı; fiyat {p['stop']:.2f} altına inerse sinyal iptal.",
                        "gecersiz_olursa": f"{p['stop']:.2f} altında kapanış / BIST 100 EMA21 altına düşerse",
                        "bekleme": f"En fazla {cfg.maks_bekleme_bar} bar; günlük barlarda ~{cfg.maks_bekleme_bar} gün"})
            out["gerekce"].append(f"{c.setup}: hacim ortalamanın {r.volume/r.vol_avg:.1f} katı, RSI {r.rsi:.0f}")
    elif c.trend:
        out["sinyal"] = "BEKLE"
        out["gerekce"].append("Trend var ama giriş tetiği (kırılım/geri çekilme) oluşmadı")
        out["izle_seviye"] = round(float(r.hh20), 2) if not np.isnan(r.hh20) else None
    return out
