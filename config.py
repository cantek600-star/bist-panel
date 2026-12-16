"""Tüm varsayımlar burada. Değerler başlangıç VARSAYIMIDIR; doğrulanmış gerçekler değildir."""
from dataclasses import dataclass


@dataclass
class Config:
    sermaye: float = 100_000.0          # TL, sanal başlangıç sermayesi
    islem_basi_risk: float = 0.0075     # sermayenin %0,75'i (brief: %0,5-1)
    maks_pozisyon_orani: float = 0.25   # tek pozisyon en fazla sermayenin %25'i
    gunluk_maks_zarar: float = 0.02     # günlük zarar limiti: sermayenin %2'si
    ust_uste_kayip_limiti: int = 3      # 3 üst üste kayıpta o gün yeni işlem yok
    min_rr: float = 2.0                 # risk/getiri alt sınırı
    komisyon: float = 0.0020            # VARSAYIM: taraf başına %0,20 (kendi kurumuna göre değiştir)
    kayma: float = 0.0010               # VARSAYIM: taraf başına %0,10 kayma
    min_gunluk_ciro_tl: float = 20_000_000  # likidite filtresi (ortalama günlük TL ciro)
    tavan_taban_yakinlik: float = 0.015     # ±%10 sınırına %1,5'ten yakınsa işlem yok
    atr_stop_carpani: float = 1.5
    hedef1_r: float = 2.0
    hedef2_r: float = 3.0
    hacim_carpani: float = 1.5          # kırılımda ortalama hacmin en az 1,5 katı
    maks_bekleme_bar: int = 24          # zaman stopu
    min_puan: int = 60                  # bunun altı "AL" olmaz
    gecikme_uyari_dk: int = 30          # seans içinde son bar bundan eskiyse veri "eski"


CFG = Config()

# Doğrula: endeks içeriği zamanla değişir. Bu liste başlangıç örneğidir.
EVREN = {
    "THYAO": "Türk Hava Yolları", "ASELS": "Aselsan", "GARAN": "Garanti BBVA", "AKBNK": "Akbank",
    "ISCTR": "İş Bankası (C)", "YKBNK": "Yapı Kredi", "KCHOL": "Koç Holding", "SAHOL": "Sabancı Holding",
    "EREGL": "Ereğli Demir Çelik", "BIMAS": "BİM Mağazalar", "TUPRS": "Tüpraş", "SASA": "SASA Polyester",
    "FROTO": "Ford Otosan", "TOASO": "Tofaş", "PGSUS": "Pegasus", "KRDMD": "Kardemir (D)",
    "SISE": "Şişecam", "TCELL": "Turkcell", "TTKOM": "Türk Telekom", "PETKM": "Petkim",
    "ENKAI": "Enka İnşaat", "ASTOR": "Astor Enerji", "ODAS": "Odaş Elektrik", "EKGYO": "Emlak Konut",
    "MGROS": "Migros", "ARCLK": "Arçelik", "VESTL": "Vestel", "DOHOL": "Doğan Holding",
}
ENDEKS_SEMBOL = "XU100"


def evren_yukle() -> dict:
    """hisseler.txt'den okur (boşluk/satır ayracı, # yorum, 'KOD;Ad'). Dosya yoksa küçük örnek listeye döner."""
    import os
    yol = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hisseler.txt")
    if not os.path.exists(yol):
        return dict(EVREN)
    out = {}
    for satir in open(yol, encoding="utf-8"):
        satir = satir.split("#", 1)[0].strip()
        for parca in satir.split():
            kod, _, ad = parca.partition(";")
            kod = kod.strip().upper()
            if kod and kod.isalnum():
                out[kod] = ad or EVREN.get(kod, kod)
    return out or dict(EVREN)
