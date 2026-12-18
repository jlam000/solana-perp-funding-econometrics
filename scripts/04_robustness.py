import os
import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.tsa.stattools import adfuller

from _paths import RAW_DIR, PROCESSED_DIR
panel = pd.read_csv(os.path.join(PROCESSED_DIR, "tidy_panel.csv"))
panel["timestamp"] = pd.to_datetime(panel["timestamp"], utc=True)

print("=== SUMMARY STATISTICS (ANNUALISED FUNDING %) ===")
for v, g in panel.groupby("venue"):
    s = g["funding_rate_ann"] * 100
    print(f"{v:10s}: n={len(s):4d}, mean={s.mean():6.2f}%, med={s.median():6.2f}%, std={s.std():6.2f}%, min={s.min():7.2f}%, max={s.max():7.2f}%")

piv = panel.pivot(index="timestamp", columns="venue", values="funding_rate_ann")
piv["CEX_mean"] = piv[["Binance", "Bybit", "OKX"]].mean(axis=1)

# H1 Robustness: 8h-averaged Drift funding vs CEX_mean
drift_8h_mean = piv["Drift"].resample("8h", origin="epoch").mean().rename("Drift_8h_mean")
h1_rob = pd.concat([piv["CEX_mean"], drift_8h_mean], axis=1).dropna()
h1_rob["spread"] = h1_rob["Drift_8h_mean"] - h1_rob["CEX_mean"]
h1_rob["d_spread"] = h1_rob["spread"].diff()
h1_rob["lag_spread"] = h1_rob["spread"].shift(1)
ecm = h1_rob[["d_spread", "lag_spread"]].dropna()
res_ecm = sm.OLS(ecm["d_spread"], sm.add_constant(ecm["lag_spread"])).fit(cov_type="HAC", cov_kwds={"maxlags": 3})
lam = res_ecm.params["lag_spread"]
hl = -np.log(2) / np.log(1 + lam) if (1 + lam) > 0 and lam < 0 else np.nan
print(f"\n=== H1 ROBUSTNESS (8H-AVERAGED DRIFT, n={len(h1_rob)}) ===")
print(f"lambda = {lam:.4f} (HAC SE = {res_ecm.bse['lag_spread']:.4f}, t = {res_ecm.tvalues['lag_spread']:.3f}, p = {res_ecm.pvalues['lag_spread']:.4e}), half-life = {hl:.2f} 8h ({hl*8:.1f}h)")

# H2 Robustness: |Binance - OKX|
klines = pd.read_csv(os.path.join(RAW_DIR, "binance_klines_8h.csv"))
klines["timestamp"] = pd.to_datetime(klines["timestamp"], utc=True).dt.floor("h")
klines = klines.sort_values("timestamp").set_index("timestamp")
klines["ret_8h"] = np.log(klines["close"] / klines["close"].shift(1))
klines["rv_7d"] = klines["ret_8h"].rolling(21).std() * np.sqrt(3 * 365)

h2_okx = piv[["Binance", "OKX"]].dropna().copy()
h2_okx["disp_bo"] = (h2_okx["Binance"] - h2_okx["OKX"]).abs()
h2_okx = h2_okx.join(klines[["rv_7d"]], how="inner").dropna()
h2_okx["lag_disp"] = h2_okx["disp_bo"].shift(1)
ar_bo = h2_okx[["disp_bo", "lag_disp"]].dropna()
res_ar_bo = sm.OLS(ar_bo["disp_bo"], sm.add_constant(ar_bo["lag_disp"])).fit(cov_type="HAC", cov_kwds={"maxlags": 6})
res_rv_bo = sm.OLS(h2_okx["disp_bo"], sm.add_constant(h2_okx["rv_7d"])).fit(cov_type="HAC", cov_kwds={"maxlags": 6})
print(f"\n=== H2 ROBUSTNESS (|Binance - OKX|, n={len(h2_okx)}) ===")
print(f"Mean = {h2_okx['disp_bo'].mean()*100:.2f}% p.a., Median = {h2_okx['disp_bo'].median()*100:.2f}% p.a.")
print(f"AR(1) phi = {res_ar_bo.params['lag_disp']:.4f} (HAC SE = {res_ar_bo.bse['lag_disp']:.4f}, p = {res_ar_bo.pvalues['lag_disp']:.4e})")
print(f"OLS disp_bo ~ RV_7d: beta_RV = {res_rv_bo.params['rv_7d']:.4f} (HAC SE = {res_rv_bo.bse['rv_7d']:.4f}, t = {res_rv_bo.tvalues['rv_7d']:.3f}, p = {res_rv_bo.pvalues['rv_7d']:.4f}), R2 = {res_rv_bo.rsquared:.4f}")
