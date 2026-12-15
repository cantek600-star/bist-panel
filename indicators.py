"""Teknik göstergeler (yalnızca geçmiş + mevcut bar kullanır, ileriye bakmaz)."""
import numpy as np
import pandas as pd


def ema(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(span=n, adjust=False, min_periods=n).mean()


def rsi(close: pd.Series, n: int = 14) -> pd.Series:
    d = close.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    rs = up / dn.replace(0, np.nan)
    out = 100 - 100 / (1 + rs)
    out[(dn == 0) & (up > 0)] = 100.0
    return out


def macd(close: pd.Series, fast=12, slow=26, sig=9):
    line = ema(close, fast) - ema(close, slow)
    signal = line.ewm(span=sig, adjust=False, min_periods=sig).mean()
    return line, signal, line - signal


def atr(df: pd.DataFrame, n: int = 14) -> pd.Series:
    pc = df["close"].shift(1)
    tr = pd.concat([df["high"] - df["low"], (df["high"] - pc).abs(), (df["low"] - pc).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()


def bollinger(close: pd.Series, n: int = 20, k: float = 2.0):
    m = close.rolling(n).mean()
    sd = close.rolling(n).std(ddof=0)
    return m - k * sd, m, m + k * sd


def vwap_session(df: pd.DataFrame) -> pd.Series:
    """Her işlem gününde sıfırlanan VWAP (gün içi veri için)."""
    tp = (df["high"] + df["low"] + df["close"]) / 3
    day = df.index.date
    pv = (tp * df["volume"]).groupby(day).cumsum()
    v = df["volume"].groupby(day).cumsum()
    return pv / v.replace(0, np.nan)


def add_all(df: pd.DataFrame, intraday: bool) -> pd.DataFrame:
    d = df.copy()
    d["ema9"], d["ema21"], d["ema50"] = ema(d.close, 9), ema(d.close, 21), ema(d.close, 50)
    d["rsi"] = rsi(d.close)
    d["macd"], d["macd_sig"], d["macd_hist"] = macd(d.close)
    d["atr"] = atr(d)
    d["bb_lo"], d["bb_mid"], d["bb_up"] = bollinger(d.close)
    d["vol_avg"] = d.volume.rolling(20).mean().shift(1)   # mevcut bar hariç ortalama
    d["hh20"] = d.high.rolling(20).max().shift(1)          # önceki 20 barın tepesi
    d["ll20"] = d.low.rolling(20).min().shift(1)
    d["vwap"] = vwap_session(d) if intraday else np.nan
    return d
