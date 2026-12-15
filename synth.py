"""SENTETİK veri — yalnızca birim testler için. Gerçek piyasayı temsil etmez."""
import numpy as np
import pandas as pd
from zoneinfo import ZoneInfo

TR = ZoneInfo("Europe/Istanbul")


def gunluk(n=400, drift=0.0, vol=0.015, seed=0, start=100.0):
    rng = np.random.default_rng(seed)
    r = rng.normal(drift, vol, n)
    c = start * np.exp(np.cumsum(r))
    o = np.r_[start, c[:-1]] * (1 + rng.normal(0, 0.002, n))
    h = np.maximum(o, c) * (1 + np.abs(rng.normal(0, 0.004, n)))
    l = np.minimum(o, c) * (1 - np.abs(rng.normal(0, 0.004, n)))
    v = rng.lognormal(15, 0.4, n)
    idx = pd.bdate_range("2024-01-01", periods=n, tz=TR) + pd.Timedelta(hours=18)
    return pd.DataFrame({"open": o, "high": h, "low": l, "close": c, "volume": v}, index=idx)


def senaryo(sonraki: list[float]):
    """Sakin yükselen trend + hacimli kırılım barı + elle yazılmış devam yolu (kapanış çarpanları)."""
    n = 120
    rng = np.random.default_rng(1)
    c = 100 * np.exp(np.cumsum(np.full(n, 0.0015) + rng.normal(0, 0.011, n)))
    o = np.r_[100, c[:-1]]
    h, l = np.maximum(o, c) * 1.002, np.minimum(o, c) * 0.998
    v = np.full(n, 1e6)
    # kırılım barı
    kc = max(c[-1] * 1.012, c[-20:].max() * 1.004)
    o = np.r_[o, c[-1]]; c = np.r_[c, kc]; h = np.r_[h, kc * 1.003]; l = np.r_[l, o[-1] * 0.999]; v = np.r_[v, 4e6]
    son = kc
    for m in sonraki:
        yeni = son * m
        o = np.r_[o, son]; c = np.r_[c, yeni]
        h = np.r_[h, max(son, yeni) * 1.001]; l = np.r_[l, min(son, yeni) * 0.999]; v = np.r_[v, 1e6]
        son = yeni
    idx = pd.bdate_range("2024-01-01", periods=len(c), tz=TR) + pd.Timedelta(hours=18)
    return pd.DataFrame({"open": o, "high": h, "low": l, "close": c, "volume": v}, index=idx)
