"""Bar bar backtest. Sinyal bar kapanışında, giriş SONRAKİ barın açılışında (ileriye bakma yok).
Aynı barda hem stop hem hedef görülürse stop varsayılır (kötümser)."""
import numpy as np
import pandas as pd
from config import Config
import indicators
import strategy
from risk import pozisyon_adedi, net_rr, RiskBekcisi


def _fill_al(cfg, fiyat):  # alış: kayma aleyhine
    return fiyat * (1 + cfg.kayma)


def _fill_sat(cfg, fiyat):
    return fiyat * (1 - cfg.kayma)


def backtest_sembol(sembol: str, df: pd.DataFrame, cfg: Config, endeks_ok: pd.Series | None, intraday: bool) -> list[dict]:
    d = indicators.add_all(df, intraday)
    k = strategy.kosullar(d, cfg)
    ok = (endeks_ok.reindex(d.index, method="ffill").fillna(False) if endeks_ok is not None
          else pd.Series(True, index=d.index))
    guard = RiskBekcisi(cfg, cfg.sermaye)
    trades, n = [], len(d)
    i = 60
    while i < n - 1:
        gun = d.index[i].date()
        izin, _ = guard.izin_var_mi(gun)
        if not (izin and k.ham_sinyal.iloc[i] and ok.iloc[i]):
            i += 1
            continue
        if strategy.puan(d, k, i, bool(ok.iloc[i])) < cfg.min_puan:
            i += 1
            continue
        p = strategy.plan(d, i, cfg)
        if not p:
            i += 1
            continue
        nxt = d.iloc[i + 1]
        entry_raw = float(nxt.open)
        if entry_raw <= p["stop"] or entry_raw >= p["hedef1"]:      # gap: plan geçersiz
            i += 1
            continue
        entry = _fill_al(cfg, entry_raw)
        if net_rr(cfg, entry, p["stop"], p["hedef1"]) < cfg.min_rr * 0.75:
            i += 1
            continue
        qty = pozisyon_adedi(cfg, cfg.sermaye, entry, p["stop"])
        if qty < 2:
            i += 1
            continue
        stop, t1, t2 = p["stop"], p["hedef1"], p["hedef2"]
        kalan, nakit, t1_alindi = qty, -entry * qty * (1 + cfg.komisyon), False
        exit_j, sebep = None, ""
        for j in range(i + 1, min(n, i + 1 + cfg.maks_bekleme_bar)):
            b = d.iloc[j]
            son_gun_bari = intraday and (j == n - 1 or d.index[j + 1].date() != d.index[j].date())
            if b.low <= stop:                                    # stop önce (kötümser)
                px = _fill_sat(cfg, min(stop, float(b.open)))
                nakit += px * kalan * (1 - cfg.komisyon); kalan = 0
                exit_j, sebep = j, "STOP" if not t1_alindi else "BAŞABAŞ/İZLEYEN STOP"
                break
            if not t1_alindi and b.high >= t1:
                yarim = qty // 2
                nakit += _fill_sat(cfg, t1) * yarim * (1 - cfg.komisyon)
                kalan -= yarim; t1_alindi = True; stop = max(stop, entry)
            if t1_alindi and b.high >= t2:
                nakit += _fill_sat(cfg, t2) * kalan * (1 - cfg.komisyon); kalan = 0
                exit_j, sebep = j, "HEDEF 2"
                break
            if son_gun_bari or j == min(n, i + 1 + cfg.maks_bekleme_bar) - 1:
                nakit += _fill_sat(cfg, float(b.close)) * kalan * (1 - cfg.komisyon); kalan = 0
                exit_j, sebep = j, "GÜN SONU" if son_gun_bari else "ZAMAN STOPU"
                break
        pnl = nakit
        risk_tl = (entry - p["stop"]) * qty
        trades.append({"hisse": sembol, "giris_zamani": d.index[i + 1], "cikis_zamani": d.index[exit_j],
                       "giris": entry, "adet": qty, "pnl": pnl, "r": pnl / risk_tl if risk_tl else 0.0, "sebep": sebep})
        guard.kapanis_bildir(d.index[exit_j].date(), pnl)
        i = exit_j + 1
    return trades


def metrikler(trades: list[dict], sermaye: float) -> dict:
    if not trades:
        return {"islem": 0, "not": "İşlem yok — kâr/zarar iddiası yapılamaz"}
    t = pd.DataFrame(trades).sort_values("cikis_zamani")
    kz = t.pnl
    kazan, kaybeden = kz[kz > 0], kz[kz <= 0]
    eq = kz.cumsum()
    dd = (eq.cummax() - eq).max()
    pf = kazan.sum() / abs(kaybeden.sum()) if kaybeden.sum() != 0 else float("inf")
    return {"islem": int(len(t)), "kazanma_orani": round(100 * len(kazan) / len(t), 1),
            "ort_kazanc": round(float(kazan.mean()), 2) if len(kazan) else 0.0,
            "ort_kayip": round(float(kaybeden.mean()), 2) if len(kaybeden) else 0.0,
            "profit_factor": round(float(pf), 2) if np.isfinite(pf) else None,
            "islem_basi_beklenen_tl": round(float(kz.mean()), 2),
            "islem_basi_beklenen_R": round(float(t.r.mean()), 2),
            "toplam_net_tl": round(float(kz.sum()), 2),
            "maks_dusus_tl": round(float(dd), 2), "maks_dusus_pct": round(100 * float(dd) / sermaye, 2),
            "yeterli_ornek": bool(len(t) >= 100)}


def tam_test(veriler: dict[str, pd.DataFrame], cfg: Config, endeks_df: pd.DataFrame | None, intraday: bool,
             bolme: float = 0.6) -> dict:
    """Zamana göre bölme: ilk %60 örneklem içi, son %40 örneklem dışı. Parametreler SABİT; optimizasyon yok."""
    endeks_ok = None
    if endeks_df is not None and len(endeks_df) > 30:
        e = indicators.ema(endeks_df.close, 21)
        endeks_ok = (endeks_df.close > e).fillna(False)
    tum = []
    for s, df in veriler.items():
        if len(df) < 120:
            continue
        tum += backtest_sembol(s, df, cfg, endeks_ok, intraday)
    if not tum:
        return {"genel": metrikler([], cfg.sermaye), "ic": metrikler([], cfg.sermaye), "dis": metrikler([], cfg.sermaye)}
    zamanlar = sorted(t["giris_zamani"] for t in tum)
    kesim = zamanlar[int(len(zamanlar) * bolme)] if len(zamanlar) > 1 else zamanlar[0]
    ic = [t for t in tum if t["giris_zamani"] < kesim]
    dis = [t for t in tum if t["giris_zamani"] >= kesim]
    return {"genel": metrikler(tum, cfg.sermaye), "ic": metrikler(ic, cfg.sermaye), "dis": metrikler(dis, cfg.sermaye),
            "kesim": str(kesim), "uyari": "Her hisse bağımsız tam sermayeyle simüle edildi (örtüşen pozisyonlar iyimser). "
                                         "Komisyon/kayma varsayımdır."}
