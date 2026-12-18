import os
import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.tsa.stattools import grangercausalitytests, adfuller

from _paths import RAW_DIR, PROCESSED_DIR
panel = pd.read_csv(os.path.join(PROCESSED_DIR, "tidy_panel.csv"))
panel["timestamp"] = pd.to_datetime(panel["timestamp"], utc=True)

# Pivot annualised funding rates
piv = panel.pivot(index="timestamp", columns="venue", values="funding_rate_ann")

# ==========================================
# H1: Lead-Lag & Mean Reversion (Drift vs CEX)
# ==========================================
print("=== H1: LEAD-LAG & MEAN REVERSION (DRIFT vs CEX COMPOSITE) ===")
cex_cols = ["Binance", "Bybit", "OKX"]
piv["CEX_mean"] = piv[cex_cols].mean(axis=1)

# Filter to 8h settlement timestamps where both CEX_mean and Drift exist
h1_df = piv[["CEX_mean", "Drift"]].dropna().copy()
print(f"H1 overlapping 8h observations: n={len(h1_df)}, {h1_df.index.min()} to {h1_df.index.max()}")

# Cross-correlation at lags -4 to +4 (positive lag k means CEX_t leads Drift_{t+k})
print("\nCross-correlation corr(CEX_t, Drift_{t+k}):")
for k in range(-4, 5):
    c = h1_df["CEX_mean"].corr(h1_df["Drift"].shift(-k))
    print(f"  lag k={k:+d} (8h): r = {c:.4f}")

# Granger causality (maxlag=3)
print("\nGranger Causality: CEX_mean -> Drift")
gc1 = grangercausalitytests(h1_df[["Drift", "CEX_mean"]], maxlag=3)
for lag, res in gc1.items():
    f_stat, p_val = res[0]["ssr_ftest"][0], res[0]["ssr_ftest"][1]
    print(f"  Lag {lag}: F={f_stat:.4f}, p={p_val:.4f}")

print("\nGranger Causality: Drift -> CEX_mean")
gc2 = grangercausalitytests(h1_df[["CEX_mean", "Drift"]], maxlag=3)
for lag, res in gc2.items():
    f_stat, p_val = res[0]["ssr_ftest"][0], res[0]["ssr_ftest"][1]
    print(f"  Lag {lag}: F={f_stat:.4f}, p={p_val:.4f}")

# Mean-reversion of spread S_t = Drift_t - CEX_mean_t
h1_df["spread"] = h1_df["Drift"] - h1_df["CEX_mean"]
h1_df["d_spread"] = h1_df["spread"].diff()
h1_df["lag_spread"] = h1_df["spread"].shift(1)
ecm = h1_df[["d_spread", "lag_spread"]].dropna()
X_ecm = sm.add_constant(ecm["lag_spread"])
res_ecm = sm.OLS(ecm["d_spread"], X_ecm).fit(cov_type="HAC", cov_kwds={"maxlags": 3})
lam = res_ecm.params["lag_spread"]
se_lam = res_ecm.bse["lag_spread"]
p_lam = res_ecm.pvalues["lag_spread"]
half_life = -np.log(2) / np.log(1 + lam) if (1 + lam) > 0 and lam < 0 else np.nan
print(f"\nSpread ECM: d_spread_t = {res_ecm.params['const']:.4f} + ({lam:.4f}) * spread_{{t-1}}")
print(f"  lambda = {lam:.4f} (HAC SE = {se_lam:.4f}, t = {res_ecm.tvalues['lag_spread']:.3f}, p = {p_lam:.4f})")
print(f"  Implied half-life = {half_life:.2f} 8h periods ({half_life*8:.1f} hours)")

# ==========================================
# H2: Dispersion Persistence & Drivers
# ==========================================
print("\n=== H2: DISPERSION PERSISTENCE & DRIVERS ===")
klines = pd.read_csv(os.path.join(RAW_DIR, "binance_klines_8h.csv"))
klines["timestamp"] = pd.to_datetime(klines["timestamp"], utc=True).dt.floor("h")
klines = klines.sort_values("timestamp").set_index("timestamp")
klines["ret_8h"] = np.log(klines["close"] / klines["close"].shift(1))
# Annualised 7-day (21-period) realised volatility
klines["rv_7d"] = klines["ret_8h"].rolling(21).std() * np.sqrt(3 * 365)

# Long-sample CEX dispersion: |Binance - Bybit| (n=1000)
h2_long = piv[["Binance", "Bybit"]].dropna().copy()
h2_long["disp_bb"] = (h2_long["Binance"] - h2_long["Bybit"]).abs()
h2_long = h2_long.join(klines[["rv_7d"]], how="inner").dropna()

# Persistence AR(1)
h2_long["lag_disp"] = h2_long["disp_bb"].shift(1)
ar_df = h2_long[["disp_bb", "lag_disp"]].dropna()
res_ar = sm.OLS(ar_df["disp_bb"], sm.add_constant(ar_df["lag_disp"])).fit(cov_type="HAC", cov_kwds={"maxlags": 6})
adf_res = adfuller(h2_long["disp_bb"])
print(f"Long-sample |Binance - Bybit| (n={len(h2_long)}):")
print(f"  Mean = {h2_long['disp_bb'].mean()*100:.2f}% p.a., Median = {h2_long['disp_bb'].median()*100:.2f}% p.a.")
print(f"  AR(1) phi = {res_ar.params['lag_disp']:.4f} (HAC SE = {res_ar.bse['lag_disp']:.4f}, p = {res_ar.pvalues['lag_disp']:.4e})")
print(f"  ADF stat = {adf_res[0]:.4f}, p = {adf_res[1]:.4e}")

# Regress dispersion on RV
res_rv = sm.OLS(h2_long["disp_bb"], sm.add_constant(h2_long["rv_7d"])).fit(cov_type="HAC", cov_kwds={"maxlags": 6})
print(f"  OLS disp_bb ~ RV_7d: beta_RV = {res_rv.params['rv_7d']:.4f} (HAC SE = {res_rv.bse['rv_7d']:.4f}, t = {res_rv.tvalues['rv_7d']:.3f}, p = {res_rv.pvalues['rv_7d']:.4f}), R2 = {res_rv.rsquared:.4f}")

# OI Concentration (HHI) over 30-day overlapping window (Binance + Bybit daily OI)
bn_oi = pd.read_csv(os.path.join(RAW_DIR, "binance_oi_1d.csv"))
bb_oi = pd.read_csv(os.path.join(RAW_DIR, "bybit_oi_1d.csv"))
bn_oi["date"] = pd.to_datetime(bn_oi["timestamp"], utc=True).dt.floor("d")
bb_oi["date"] = pd.to_datetime(bb_oi["timestamp"], utc=True).dt.floor("d")
oi_m = pd.merge(
    bn_oi[["date", "sumOpenInterestValue"]].rename(columns={"sumOpenInterestValue": "bn_oi"}),
    bb_oi[["date", "openInterest"]].rename(columns={"openInterest": "bb_oi_base"}),
    on="date"
)
# Convert bb_oi_base to USD using daily close
daily_px = klines["close"].resample("1D").last().reset_index()
daily_px["date"] = daily_px["timestamp"].dt.floor("d")
oi_m = pd.merge(oi_m, daily_px[["date", "close"]], on="date")
oi_m["bb_oi"] = oi_m["bb_oi_base"].astype(float) * oi_m["close"]
oi_m["bn_oi"] = oi_m["bn_oi"].astype(float)
tot_oi = oi_m["bn_oi"] + oi_m["bb_oi"]
oi_m["hhi"] = (oi_m["bn_oi"] / tot_oi) ** 2 + (oi_m["bb_oi"] / tot_oi) ** 2

h2_daily = h2_long.resample("1D").mean().reset_index().rename(columns={"timestamp": "date"})
h2_oi = pd.merge(h2_daily, oi_m[["date", "hhi"]], on="date").dropna()
X_h2 = sm.add_constant(h2_oi[["rv_7d", "hhi"]])
res_h2_oi = sm.OLS(h2_oi["disp_bb"], X_h2).fit(cov_type="HAC", cov_kwds={"maxlags": 3})
print(f"\nDaily Dispersion ~ RV_7d + HHI (n={len(h2_oi)} days):")
for col in ["rv_7d", "hhi"]:
    print(f"  {col:6s}: beta = {res_h2_oi.params[col]:.4f} (HAC SE = {res_h2_oi.bse[col]:.4f}, t = {res_h2_oi.tvalues[col]:.3f}, p = {res_h2_oi.pvalues[col]:.4f})")
print(f"  R2 = {res_h2_oi.rsquared:.4f}")

# ==========================================
# H3: CME SOL Futures Basis
# ==========================================
print("\n=== H3: CME SOL FUTURES BASIS ===")
print("UNTESTED: Yahoo Finance SOL=F returned only 1 observation (2026-12-17). Historical CME settlement series unavailable via public REST.")

# ==========================================
# H4: Liquidation Cascades (Drift on-chain)
# ==========================================
print("\n=== H4: LIQUIDATION CASCADES (DRIFT ON-CHAIN) ===")
liq = pd.read_csv(os.path.join(RAW_DIR, "drift_liquidations.csv"))
liq["timestamp"] = pd.to_datetime(liq["ts"], unit="s", utc=True).dt.floor("h")
hourly_liq = liq.groupby("timestamp").size().rename("liq_count")
print(f"Drift liquidations: total={len(liq)} events across {len(hourly_liq)} active hours, {liq['timestamp'].min()} to {liq['timestamp'].max()}")
print(f"Hourly liq count: mean={hourly_liq.mean():.2f}, median={hourly_liq.median():.1f}, p95={hourly_liq.quantile(0.95):.1f}, max={hourly_liq.max()}")
cascade_hours = hourly_liq[hourly_liq >= 10]
print(f"Pre-registered cascade rule (liq_count >= 10/hour): {len(cascade_hours)} cascade hours identified:")
for ts, cnt in cascade_hours.items():
    print(f"  {ts}: {cnt} liquidations")
