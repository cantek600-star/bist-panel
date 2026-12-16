# BIST Gün İçi Panel (ücretsiz sürüm)

Karar destek paneli. **Gerçek emir göndermez.** Kâr garantisi vermez.

## Ne yapar
- `hisseler.txt` içindeki tüm hisseleri (~550) iki aşamada tarar (günlük likidite elemesi, sonra en likit 120 hisse için 15 dk analiz), BIST 100 yönünü kontrol eder, AL / BEKLE / İŞLEM YAPMA üretir.
- Giriş, stop, 2 hedef, maliyet sonrası risk/getiri, sinyal gücü, veri saati ve veri durumu gösterir.
- Sanal (paper) işlem, günlük performans, risk analizi. Günlük zarar limiti ve 3 üst üste kayıp koruması.

## Veri (önemli)
- Varsayılan kaynak Yahoo Finance: **gayriresmi, gecikmeli, kesinti olabilir**. Gerçek zamanlı DEĞİL.
- Veri alınamazsa panel hata gösterir, sahte veri üretmez.
- `BOT_INTERVAL=15m` (varsayılan, gün içi, ~15 dk gecikmeli) ya da `1d` (günlük).
- Kendi geçmiş verin için: `BOT_KAYNAK=csv:/klasor` (SEMBOL.csv: datetime,open,high,low,close,volume).

## iPad'den kullanım (bilgisayar gerekmez)
1. Klasörü bir GitHub deposuna yükle.
2. render.com → New → Blueprint → depoyu seç (render.yaml hazır, ücretsiz plan).
3. Verilen adresi Safari'de aç → Paylaş → Ana Ekrana Ekle.
Not: ücretsiz planda uyku modu vardır, ilk açılış ~1 dk sürer; paper.db yeniden dağıtımda sıfırlanabilir.

## Test
`python3 tests/test_core.py` (10 birim test; sentetik veri kullanır).

## Ayarlar
`config.py`: sermaye, risk %, limitler, komisyon/kayma (kendi kurumuna göre güncelle), evren listesi (endeks içeriği doğrulanmalı).

## Hisse listesi
`hisseler.txt` hafızadan derlenmiştir, resmi liste değildir. Güncel liste için KAP'tan (Şirketler) kontrol et; kod ekle/sil.
