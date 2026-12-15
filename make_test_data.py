"""SENTETİK CSV üretir (yalnızca panel testi içindir; gerçek piyasa değildir)."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from tests import synth
from config import EVREN, ENDEKS_SEMBOL
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
for i, s in enumerate(list(EVREN) + [ENDEKS_SEMBOL]):
    d = synth.gunluk(300, drift=0.001, seed=i)
    import pandas as pd; kayma = pd.Timestamp.now(tz='Europe/Istanbul').normalize() - d.index[-1].normalize(); d.index = d.index + kayma  # son bar bugün (test için)
    d.index.name = "datetime"; d.to_csv(f"{out}/{s}.csv")
print("yazıldı:", out)
