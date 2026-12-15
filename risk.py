"""Risk yönetimi: pozisyon boyutu, maliyetler, günlük limit ve üst üste kayıp koruması."""
import math
from config import Config


def pozisyon_adedi(cfg: Config, sermaye: float, giris: float, stop: float) -> int:
    risk_tl = sermaye * cfg.islem_basi_risk
    mesafe = giris - stop
    if mesafe <= 0:
        return 0
    # Maliyetleri de stop mesafesine ekle: gerçek kayıp = mesafe + giriş/çıkış maliyeti
    birim_risk = mesafe + giris * (cfg.komisyon + cfg.kayma) * 2
    adet = math.floor(risk_tl / birim_risk)
    maks_adet = math.floor(sermaye * cfg.maks_pozisyon_orani / giris)
    return max(0, min(adet, maks_adet))


def net_rr(cfg: Config, giris: float, stop: float, hedef: float) -> float:
    """Maliyet sonrası risk/getiri."""
    m = giris * (cfg.komisyon + cfg.kayma) * 2
    risk = (giris - stop) + m
    getiri = (hedef - giris) - m
    return getiri / risk if risk > 0 else 0.0


def tavan_taban_yakin(cfg: Config, fiyat: float, onceki_kapanis: float) -> bool:
    if not onceki_kapanis:
        return False
    d = fiyat / onceki_kapanis - 1
    return abs(d) >= 0.10 - cfg.tavan_taban_yakinlik


class RiskBekcisi:
    """Günlük zarar limiti + üst üste kayıp durdurucu. Gün değişince sıfırlanır."""

    def __init__(self, cfg: Config, sermaye: float):
        self.cfg, self.sermaye = cfg, sermaye
        self.gun = None
        self.gunluk_pnl = 0.0
        self.ardisik_kayip = 0

    def _gun(self, gun):
        if gun != self.gun:
            self.gun, self.gunluk_pnl, self.ardisik_kayip = gun, 0.0, 0

    def kapanis_bildir(self, gun, pnl: float):
        self._gun(gun)
        self.gunluk_pnl += pnl
        self.ardisik_kayip = self.ardisik_kayip + 1 if pnl < 0 else 0

    def izin_var_mi(self, gun) -> tuple[bool, str]:
        self._gun(gun)
        if self.gunluk_pnl <= -self.cfg.gunluk_maks_zarar * self.sermaye:
            return False, "Günlük maksimum zarar limitine ulaşıldı"
        if self.ardisik_kayip >= self.cfg.ust_uste_kayip_limiti:
            return False, f"{self.ardisik_kayip} üst üste kayıp: bugün yeni işlem yok"
        return True, ""
