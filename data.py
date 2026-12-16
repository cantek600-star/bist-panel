"""Veri adaptörleri. Hiçbiri uydurma veri üretmez; sentetik veri yalnızca testlerde kullanılır."""
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pandas as pd
import requests

TR = ZoneInfo("Europe/Istanbul")
UA = {"User-Agent": "Mozilla/5.0 (bist-panel)"}


@dataclass
class VeriDurumu:
    kaynak: str
    son_bar: datetime | None
    yas_dk: float | None
    seans_acik: bool
    etiket: str      # "GECİKMELİ (doğrulanmadı)" / "ESKİ VERİ" / "PİYASA KAPALI - son kapanış"
    guvenilir: bool  # False ise sinyal üretilmez


def seans_acik_mi(now: datetime | None = None) -> bool:
    now = (now or datetime.now(TR)).astimezone(TR)
    return now.weekday() < 5 and (10, 0) <= (now.hour, now.minute) < (18, 10)  # resmi tatiller dikkate alınmaz


def durum_hesapla(kaynak: str, df: pd.DataFrame, gecikme_uyari_dk: int, now: datetime | None = None) -> VeriDurumu:
    now = (now or datetime.now(TR)).astimezone(TR)
    if df is None or df.empty:
        return VeriDurumu(kaynak, None, None, seans_acik_mi(now), "VERİ YOK", False)
    son = df.index[-1].to_pydatetime()
    yas = (now - son).total_seconds() / 60
    acik = seans_acik_mi(now)
    if acik and yas > gecikme_uyari_dk:
        return VeriDurumu(kaynak, son, yas, acik, "ESKİ VERİ (seans açık ama bar eski)", False)
    if not acik:
        return VeriDurumu(kaynak, son, yas, acik, "PİYASA KAPALI - son kapanış verisi", True)
    return VeriDurumu(kaynak, son, yas, acik, "GECİKMELİ olabilir (genelde ~15 dk, doğrulanmadı)", True)


class YahooKaynak:
    """Yahoo Finance chart uç noktası (resmi/lisanslı BIST kaynağı DEĞİLDİR; kesinti ve gecikme olabilir)."""
    ad = "Yahoo Finance (gecikmeli, gayriresmi)"
    URL = "https://query1.finance.yahoo.com/v8/finance/chart/{sym}.IS"

    def __init__(self, ttl: int = 120):
        self.ttl, self._cache = ttl, {}

    def bars(self, sembol: str, interval: str = "15m", rng: str = "30d") -> pd.DataFrame:
        key = (sembol, interval, rng)
        hit = self._cache.get(key)
        ttl = 3600 if interval == "1d" else self.ttl      # günlük barlar sık değişmez
        if hit and time.time() - hit[0] < ttl:
            return hit[1]
        for deneme in range(3):                            # 429/5xx için kısa bekleyip yeniden dene
            r = requests.get(self.URL.format(sym=sembol), params={"interval": interval, "range": rng},
                             headers=UA, timeout=15)
            if r.status_code in (429, 500, 502, 503) and deneme < 2:
                time.sleep(1.5 * (deneme + 1))
                continue
            break
        r.raise_for_status()
        res = r.json()["chart"]["result"]
        if not res:
            raise ValueError(f"{sembol}: veri dönmedi")
        res = res[0]
        q = res["indicators"]["quote"][0]
        idx = pd.to_datetime(res["timestamp"], unit="s", utc=True).tz_convert(TR)
        df = pd.DataFrame({"open": q["open"], "high": q["high"], "low": q["low"],
                           "close": q["close"], "volume": q["volume"]}, index=idx)
        df = df.dropna(subset=["open", "high", "low", "close"])
        df["volume"] = df["volume"].fillna(0)
        self._cache[key] = (time.time(), df)
        return df


class CsvKaynak:
    """Kendi indirdiğin geçmiş veri: <klasor>/<SEMBOL>.csv  (sütunlar: datetime,open,high,low,close,volume)."""
    ad = "CSV (kullanıcı verisi)"

    def __init__(self, klasor: str):
        self.klasor = klasor

    def bars(self, sembol: str, interval: str = "", rng: str = "") -> pd.DataFrame:
        df = pd.read_csv(f"{self.klasor}/{sembol}.csv", parse_dates=["datetime"], index_col="datetime")
        if df.index.tz is None:
            df.index = df.index.tz_localize(TR)
        return df.sort_index()
