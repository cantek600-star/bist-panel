import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import numpy as np, pandas as pd
from config import Config
import indicators as ind, strategy, risk, backtest
from tests import synth

cfg = Config()
cfg_dusuk = Config(komisyon=0.0002, kayma=0.0003)   # senaryo testleri için düşük maliyet varsayımı
SONUC = []
def test(f):
    try:
        f(); SONUC.append((f.__name__, "GEÇTİ", ""))
    except Exception as e:
        SONUC.append((f.__name__, "KALDI", repr(e)))
    return f

@test
def gostergeler_temel():
    s = pd.Series(np.arange(1, 100, dtype=float))
    assert abs(ind.rsi(s).iloc[-1] - 100) < 1e-9
    assert abs(ind.ema(pd.Series([5.0] * 50), 9).iloc[-1] - 5) < 1e-9
    d = synth.gunluk(200); assert (ind.atr(d).dropna() > 0).all()

@test
def ileriye_bakma_yok():
    d = synth.gunluk(300, seed=3)
    a = ind.add_all(d, False)
    d2 = d.copy(); d2.iloc[200:, :] = d2.iloc[200:, :] * 1.5   # gelecek bozuldu
    b = ind.add_all(d2, False)
    cols = ["ema9", "ema21", "ema50", "rsi", "macd", "atr", "bb_up", "vol_avg", "hh20"]
    pd.testing.assert_frame_equal(a.iloc[:200][cols], b.iloc[:200][cols])
    ka, kb = strategy.kosullar(a, cfg), strategy.kosullar(b, cfg)
    assert (ka.ham_sinyal.iloc[:200] == kb.ham_sinyal.iloc[:200]).all()

@test
def pozisyon_boyutu_riski_asmaz():
    for g, s in [(100, 97), (50, 49.2), (250, 240)]:
        q = risk.pozisyon_adedi(cfg, cfg.sermaye, g, s)
        gercek_kayip = q * ((g - s) + g * (cfg.komisyon + cfg.kayma) * 2)
        assert gercek_kayip <= cfg.sermaye * cfg.islem_basi_risk + 1e-6
        assert q * g <= cfg.sermaye * cfg.maks_pozisyon_orani + 1e-6
    assert risk.pozisyon_adedi(cfg, 1e5, 100, 100) == 0

@test
def maliyetli_rr_daha_dusuk():
    ham = (110 - 100) / (100 - 95)
    assert risk.net_rr(cfg, 100, 95, 110) < ham

@test
def risk_bekcisi():
    g = risk.RiskBekcisi(cfg, 1e5)
    import datetime as dt
    gun = dt.date(2024, 1, 2)
    assert g.izin_var_mi(gun)[0]
    for _ in range(3): g.kapanis_bildir(gun, -100)
    assert not g.izin_var_mi(gun)[0]
    assert g.izin_var_mi(dt.date(2024, 1, 3))[0]            # yeni gün sıfırlar
    g2 = risk.RiskBekcisi(cfg, 1e5); g2.kapanis_bildir(gun, -2500)
    assert not g2.izin_var_mi(gun)[0]                        # günlük limit

@test
def tavan_taban():
    assert risk.tavan_taban_yakin(cfg, 109.0, 100) and risk.tavan_taban_yakin(cfg, 91.0, 100)
    assert not risk.tavan_taban_yakin(cfg, 103.0, 100)

def _hedef_islem(d):
    ok = pd.Series(d.index >= d.index[120], index=d.index)   # yalnızca kurgulanan bardan itibaren işleme izin ver
    t = backtest.backtest_sembol("TEST", d, cfg_dusuk, ok, False)
    hedef = [x for x in t if x["giris_zamani"] == d.index[121]]   # kurguladığım kırılım barından sonraki bar
    assert hedef, "kurgulanan kırılımda işlem açılmadı"
    return hedef[0]

@test
def senaryo_stop_yolu():
    x = _hedef_islem(synth.senaryo([0.97, 0.95, 0.94, 0.94]))
    assert x["sebep"] == "STOP" and x["pnl"] < 0
    assert -1.6 < x["r"] < -0.8, x["r"]

@test
def senaryo_hedef_yolu():
    x = _hedef_islem(synth.senaryo([1.02] * 14))
    assert x["pnl"] > 0 and x["sebep"] == "HEDEF 2", x
    assert 1.5 < x["r"] < 3.5, x["r"]

@test
def maliyet_sonucu_kotulestirir():
    veriler = {f"S{i}": synth.gunluk(600, drift=0.0008, seed=i) for i in range(12)}
    c0 = Config(komisyon=0.0, kayma=0.0)
    m0 = backtest.tam_test(veriler, c0, None, False)["genel"]
    m1 = backtest.tam_test(veriler, cfg, None, False)["genel"]
    assert m0["islem"] > 0 and m1["islem"] > 0
    assert m1["toplam_net_tl"] < m0["toplam_net_tl"]

@test
def edge_yok_rastgele_veride_kazanc_iddiasi_yok():
    veriler = {f"R{i}": synth.gunluk(800, drift=0.0, seed=100 + i) for i in range(20)}
    m = backtest.tam_test(veriler, cfg, None, False)["genel"]
    print("   [bilgi] sıfır-drift sentetik veri:", {k: m.get(k) for k in ("islem", "kazanma_orani", "profit_factor", "islem_basi_beklenen_R")})
    assert m["islem"] == 0 or m["islem_basi_beklenen_R"] < 0.3

for ad, durum, ayrinti in SONUC:
    print(f"{durum:6} {ad} {ayrinti}")
print("\nToplam:", sum(1 for s in SONUC if s[1] == "GEÇTİ"), "/", len(SONUC))
sys.exit(0 if all(s[1] == "GEÇTİ" for s in SONUC) else 1)
