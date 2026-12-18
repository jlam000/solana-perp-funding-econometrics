import os
import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.tsa.stattools import adfuller
from scipy import stats

from _paths import RAW_DIR, PROCESSED_DIR
panel = pd.read_csv(os.path.join(PROCESSED_DIR, "tidy_panel.csv"))
panel["timestamp"] = pd.to_datetime(panel["timestamp"], utc=True)

print("=== 1. PANEL COVERAGE & GAP AUDIT ===")
for v, freq in [("Binance", "8h"), ("Bybit", "8h"), ("OKX", "8h"), ("Drift", "1h")]:
    sub = panel[panel["venue"] == v].sort_values("timestamp")
    t0, t1 = sub["timestamp"].min(), sub["timestamp"].max()
    expected = pd.date_range(t0, t1, freq=freq, tz="UTC")
    missing = expected.difference(pd.DatetimeIndex(sub["timestamp"]))
    print(f"{v:8s} ({freq}): actual={len(sub):4d}, expected={len(expected):4d}, missing={len(missing):3d}, start={t0}, end={t1}")

piv = panel.pivot(index="timestamp", columns="venue", values="funding_rate_ann")
piv["CEX_mean"] = piv[["Binance", "Bybit", "OKX"]].mean(axis=1)

print("\n=== 2. H1 DETAILED DIAGNOSTICS ===")
h1 = piv[["CEX_mean", "Binance", "Bybit", "OKX", "Drift"]].dropna().copy()
h1["spread"] = h1["Drift"] - h1["CEX_mean"]
s_pct = h1["spread"] * 100
print(f"Aligned 8h obs: n={len(h1)}")
print(f"Drift (aligned 8h) mean={h1['Drift'].mean()*100:.2f}%, std={h1['Drift'].std()*100:.2f}%")
print(f"CEX_mean (aligned) mean={h1['CEX_mean'].mean()*100:.2f}%, std={h1['CEX_mean'].std()*100:.2f}%")
print(f"Spread (Drift - CEX_mean): mean={s_pct.mean():.2f}%, med={s_pct.median():.2f}%, std={s_pct.std():.2f}%, min={s_pct.min():.2f}%, max={s_pct.max():.2f}%")
t_sp, p_sp = stats.ttest_1samp(s_pct, 0.0)
print(f"One-sample t-test (spread == 0): t={t_sp:.3f}, p={p_sp:.4e}")
adf_sp = adfuller(h1["spread"])
print(f"Spread ADF: stat={adf_sp[0]:.4f}, p={adf_sp[1]:.4e}")

# VAR(1) on [Drift, CEX_mean]
var_mod = sm.tsa.VAR(h1[["Drift", "CEX_mean"]])
var_res = var_mod.fit(1)
print("\nVAR(1) coefficients:")
print(var_res.summary().tables[1] if hasattr(var_res.summary(), "tables") else var_res.params)
irf = var_res.irf(6)
print("IRF: response of Drift to 1-unit CEX_mean shock (h=0..5):")
print(np.round(irf.irfs[:, 0, 1], 4))

print("\n=== 3. H2 DETAILED DIAGNOSTICS ===")
klines = pd.read_csv(os.path.join(RAW_DIR, "binance_klines_8h.csv"))
klines["timestamp"] = pd.to_datetime(klines["timestamp"], utc=True).dt.floor("h")
klines = klines.sort_values("timestamp").set_index("timestamp")
klines["ret_8h"] = np.log(klines["close"] / klines["close"].shift(1))
klines["rv_7d"] = klines["ret_8h"].rolling(21).std() * np.sqrt(3 * 365)

h2_long = piv[["Binance", "Bybit"]].dropna().copy()
h2_long["disp_bb"] = (h2_long["Binance"] - h2_long["Bybit"]).abs()
h2_long = h2_long.join(klines[["rv_7d"]], how="inner").dropna()
print(f"RV_7d (n={len(h2_long)}): mean={h2_long['rv_7d'].mean()*100:.2f}%, med={h2_long['rv_7d'].median()*100:.2f}%, min={h2_long['rv_7d'].min()*100:.2f}%, max={h2_long['rv_7d'].max()*100:.2f}%")

# 4-venue dispersion over overlapping 8h window
h1["disp_4v"] = h1[["Binance", "Bybit", "OKX", "Drift"]].std(axis=1)
h1_rv = h1.join(klines[["rv_7d"]], how="inner").dropna()
res_4v = sm.OLS(h1_rv["disp_4v"], sm.add_constant(h1_rv["rv_7d"])).fit(cov_type="HAC", cov_kwds={"maxlags": 3})
print(f"4-venue dispersion (n={len(h1_rv)}): mean={h1_rv['disp_4v'].mean()*100:.2f}%, OLS ~ RV_7d: beta={res_4v.params['rv_7d']:.4f} (SE={res_4v.bse['rv_7d']:.4f}, p={res_4v.pvalues['rv_7d']:.4f}), R2={res_4v.rsquared:.4f}")

# OI stats
bn_oi = pd.read_csv(os.path.join(RAW_DIR, "binance_oi_1d.csv"))
bb_oi = pd.read_csv(os.path.join(RAW_DIR, "bybit_oi_1d.csv"))
bn_oi["date"] = pd.to_datetime(bn_oi["timestamp"], utc=True).dt.floor("D")
bb_oi["date"] = pd.to_datetime(bb_oi["timestamp"], utc=True).dt.floor("D")
daily_px = klines["close"].resample("1D").last().reset_index()
daily_px["date"] = daily_px["timestamp"].dt.floor("D")
oi_m = pd.merge(
    bn_oi[["date", "sumOpenInterestValue"]].rename(columns={"sumOpenInterestValue": "bn_oi"}),
    bb_oi[["date", "openInterest"]].rename(columns={"openInterest": "bb_oi_base"}),
    on="date"
).merge(daily_px[["date", "close"]], on="date")
oi_m["bn_oi"] = oi_m["bn_oi"].astype(float)
oi_m["bb_oi"] = oi_m["bb_oi_base"].astype(float) * oi_m["close"]
tot = oi_m["bn_oi"] + oi_m["bb_oi"]
oi_m["hhi"] = (oi_m["bn_oi"] / tot) ** 2 + (oi_m["bb_oi"] / tot) ** 2
print(f"OI (n={len(oi_m)} days): Binance mean=${oi_m['bn_oi'].mean()/1e6:.1f}M, Bybit mean=${oi_m['bb_oi'].mean()/1e6:.1f}M")
print(f"HHI: mean={oi_m['hhi'].mean():.4f}, min={oi_m['hhi'].min():.4f}, max={oi_m['hhi'].max():.4f}, std={oi_m['hhi'].std():.4f}")

print("\n=== 4. H4 DETAILED EVENT STUDY (DRIFT LIQUIDATIONS) ===")
liq = pd.read_csv(os.path.join(RAW_DIR, "drift_liquidations.csv"))
print("Liquidation types:", liq["liquidationType"].value_counts().to_dict())
print(f"Unique liquidated users: {liq['user'].nunique()}")
liq["timestamp"] = pd.to_datetime(liq["ts"], unit="s", utc=True).dt.floor("h")
hourly_liq = liq.groupby("timestamp").size().rename("liq_count")

drift_raw = pd.read_csv(os.path.join(RAW_DIR, "drift_funding.csv"))
drift_raw["timestamp"] = pd.to_datetime(drift_raw["ts"], unit="s", utc=True).dt.floor("h")
drift_raw = drift_raw.drop_duplicates(subset=["timestamp"]).sort_values("timestamp").set_index("timestamp")
drift_raw["oracle"] = pd.to_numeric(drift_raw["oraclePriceTwap"])
drift_raw["mark"] = pd.to_numeric(drift_raw["markPriceTwap"])
drift_raw["ret_1h"] = np.log(drift_raw["oracle"] / drift_raw["oracle"].shift(1))
drift_raw["abs_ret_1h"] = drift_raw["ret_1h"].abs()
drift_raw["basis_bps"] = (drift_raw["mark"] - drift_raw["oracle"]) / drift_raw["oracle"] * 10000
drift_raw["fr_ann_pct"] = pd.to_numeric(drift_raw["fundingRate"]) / drift_raw["oracle"] * 24 * 365 * 100

ev = drift_raw.join(hourly_liq, how="left")
ev["liq_count"] = ev["liq_count"].fillna(0)
ev["is_cascade"] = ev["liq_count"] >= 10

casc = ev[ev["is_cascade"]]
non_casc = ev[~ev["is_cascade"]].dropna(subset=["abs_ret_1h"])
print("\nCascade hours detail:")
print(casc[["liq_count", "oracle", "ret_1h", "basis_bps", "fr_ann_pct"]])

print(f"\nComparison Cascade (n={len(casc)}) vs Non-Cascade (n={len(non_casc)}):")
print(f"  Mean |1h return|: cascade={casc['abs_ret_1h'].mean()*100:.3f}%, non-cascade={non_casc['abs_ret_1h'].mean()*100:.3f}%")
print(f"  Mean 1h return:   cascade={casc['ret_1h'].mean()*100:.3f}%, non-cascade={non_casc['ret_1h'].mean()*100:.3f}%")
print(f"  Mean |basis| bps: cascade={casc['basis_bps'].abs().mean():.2f} bps, non-cascade={non_casc['basis_bps'].abs().mean():.2f} bps")
u_stat, p_u = stats.mannwhitneyu(casc["abs_ret_1h"].dropna(), non_casc["abs_ret_1h"], alternative="greater")
print(f"  Mann-Whitney U (|ret_1h| cascade > non-cascade): U={u_stat:.1f}, p={p_u:.4e}")
u_b, p_ub = stats.mannwhitneyu(casc["basis_bps"].abs().dropna(), non_casc["basis_bps"].abs().dropna(), alternative="greater")
print(f"  Mann-Whitney U (|basis| cascade > non-cascade): U={u_b:.1f}, p={p_ub:.4e}")
