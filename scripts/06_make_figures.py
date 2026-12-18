import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

from _paths import RAW_DIR, PROCESSED_DIR, FIG_DIR
os.makedirs(FIG_DIR, exist_ok=True)

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 10,
    "axes.titlesize": 11,
    "axes.labelsize": 10,
    "legend.fontsize": 8.5,
    "figure.dpi": 200,
    "axes.spines.top": False,
    "axes.spines.right": False,
})

panel = pd.read_csv(os.path.join(PROCESSED_DIR, "tidy_panel.csv"))
panel["timestamp"] = pd.to_datetime(panel["timestamp"], utc=True)
piv = panel.pivot(index="timestamp", columns="venue", values="funding_rate_ann") * 100
piv["CEX_mean"] = piv[["Binance", "Bybit", "OKX"]].mean(axis=1)

# --- Figure 1: Funding Rate Time Series (CEX Long + Drift Overlay) ---
fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 6.5), gridspec_kw={"height_ratios": [1, 1]})
ax1.plot(piv.index, piv["Binance"], label="Binance (8h)", lw=0.9, alpha=0.85)
ax1.plot(piv.index, piv["Bybit"], label="Bybit (8h)", lw=0.9, alpha=0.75)
ax1.plot(piv.index, piv["OKX"], label="OKX (8h)", lw=1.0, alpha=0.85)
ax1.axhline(0, color="black", lw=0.6, ls="--")
ax1.set_title("Panel A: Centralised SOL Perpetual Annualised Funding Rates (Jan–Dec 2026)")
ax1.set_ylabel("Funding Rate (% p.a.)")
ax1.legend(loc="lower left", ncol=3, frameon=False)
ax1.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))

sub = piv.loc["2026-11-16":].copy()
drift_s = sub["Drift"].asfreq("1h")
cex_s = sub["CEX_mean"].dropna()
ax2.plot(drift_s.index, drift_s, label="Drift SOL-PERP (1h)", lw=0.9, color="#d62728", alpha=0.8)
ax2.plot(cex_s.index, cex_s, label="CEX Composite (Binance/Bybit/OKX 8h)", lw=1.4, color="#1f77b4")
ax2.axhline(0, color="black", lw=0.6, ls="--")
ax2.set_title("Panel B: On-Chain (Drift) vs. CEX Composite Funding Rates (Nov–Dec 2026)")
ax2.set_ylabel("Funding Rate (% p.a.)")
ax2.legend(loc="lower left", ncol=2, frameon=False)
ax2.xaxis.set_major_locator(mdates.DayLocator(interval=5))
ax2.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))

plt.tight_layout()
plt.savefig(os.path.join(FIG_DIR, "fig1_funding_timeseries.png"), bbox_inches="tight")
plt.close()

# --- Figure 2: H1 Spread & Lead-Lag CCF ---
h1 = piv[["CEX_mean", "Drift"]].dropna().copy()
h1["spread"] = h1["Drift"] - h1["CEX_mean"]

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 3.8), gridspec_kw={"width_ratios": [1.4, 1]})
ax1.plot(h1.index, h1["spread"], color="#2ca02c", lw=1.1)
ax1.axhline(h1["spread"].mean(), color="black", lw=0.9, ls="--", label=f"Mean = {h1['spread'].mean():.2f}% p.a.")
ax1.axhline(0, color="gray", lw=0.6, ls=":")
ax1.set_title("Panel A: Drift - CEX Composite Spread (8h Aligned)")
ax1.set_ylabel("Spread (% p.a.)")
ax1.legend(frameon=False)
ax1.xaxis.set_major_locator(mdates.DayLocator(interval=4))
ax1.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))

lags = list(range(-4, 5))
ccfs = [h1["CEX_mean"].corr(h1["Drift"].shift(-k)) for k in lags]
colors = ["#1f77b4" if k >= 0 else "#7f7f7f" for k in lags]
ax2.bar(lags, ccfs, color=colors, width=0.6)
ax2.axhline(1.96 / np.sqrt(len(h1)), color="red", lw=0.8, ls="--", label="95% CI (+/-0.21)")
ax2.axhline(-1.96 / np.sqrt(len(h1)), color="red", lw=0.8, ls="--")
ax2.axhline(0, color="black", lw=0.6)
ax2.set_title("Panel B: Cross-Correlation corr(CEX_t, Drift_{t+k})")
ax2.set_xlabel("Lag k (8-hour periods; k > 0 means CEX leads)")
ax2.set_ylabel("Correlation")
ax2.legend(frameon=False)

plt.tight_layout()
plt.savefig(os.path.join(FIG_DIR, "fig2_h1_spread_and_ccf.png"), bbox_inches="tight")
plt.close()

# --- Figure 3: H2 Dispersion & Realised Volatility ---
klines = pd.read_csv(os.path.join(RAW_DIR, "binance_klines_8h.csv"))
klines["timestamp"] = pd.to_datetime(klines["timestamp"], utc=True).dt.floor("h")
klines = klines.sort_values("timestamp").set_index("timestamp")
klines["ret_8h"] = np.log(klines["close"] / klines["close"].shift(1))
klines["rv_7d"] = klines["ret_8h"].rolling(21).std() * np.sqrt(3 * 365) * 100

h2 = piv[["Binance", "Bybit"]].dropna().copy()
h2["disp_bb"] = (h2["Binance"] - h2["Bybit"]).abs()
h2 = h2.join(klines[["rv_7d"]], how="inner").dropna()

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 3.8), gridspec_kw={"width_ratios": [1.4, 1]})
ax1.plot(h2.index, h2["disp_bb"], color="#9467bd", lw=0.8, alpha=0.8, label="|Binance - Bybit| (% p.a.)")
ax1_t = ax1.twinx()
ax1_t.plot(h2.index, h2["rv_7d"], color="#ff7f0e", lw=1.0, alpha=0.85, label="7d Realised Vol (% p.a.)")
ax1_t.spines["top"].set_visible(False)
ax1.set_title("Panel A: CEX Funding Dispersion vs. 7d Realised Vol")
ax1.set_ylabel("Dispersion (% p.a.)", color="#9467bd")
ax1_t.set_ylabel("Realised Vol (% p.a.)", color="#ff7f0e")
ax1.xaxis.set_major_locator(mdates.MonthLocator(interval=2))
ax1.xaxis.set_major_formatter(mdates.DateFormatter("%b %y"))

ax2.scatter(h2["rv_7d"], h2["disp_bb"], s=8, alpha=0.35, color="#1f77b4")
m, b = np.polyfit(h2["rv_7d"], h2["disp_bb"], 1)
xs = np.linspace(h2["rv_7d"].min(), h2["rv_7d"].max(), 100)
ax2.plot(xs, m * xs + b, color="#d62728", lw=1.5, label=f"OLS slope = {m:.4f} (p=0.034)")
ax2.set_title("Panel B: Dispersion vs. Realised Volatility (n=979)")
ax2.set_xlabel("7-Day Realised Volatility (% p.a.)")
ax2.set_ylabel("|Binance - Bybit| (% p.a.)")
ax2.legend(frameon=False)

plt.tight_layout()
plt.savefig(os.path.join(FIG_DIR, "fig3_h2_dispersion_rv.png"), bbox_inches="tight")
plt.close()

# --- Figure 4: H4 Drift Liquidations & Oracle Price ---
liq = pd.read_csv(os.path.join(RAW_DIR, "drift_liquidations.csv"))
liq["timestamp"] = pd.to_datetime(liq["ts"], unit="s", utc=True).dt.floor("h")
hourly_liq = liq.groupby("timestamp").size().rename("liq_count")

drift_raw = pd.read_csv(os.path.join(RAW_DIR, "drift_funding.csv"))
drift_raw["timestamp"] = pd.to_datetime(drift_raw["ts"], unit="s", utc=True).dt.floor("h")
drift_raw = drift_raw.drop_duplicates(subset=["timestamp"]).sort_values("timestamp").set_index("timestamp")
drift_raw["oracle"] = pd.to_numeric(drift_raw["oraclePriceTwap"])
drift_raw["ret_1h"] = np.log(drift_raw["oracle"] / drift_raw["oracle"].shift(1)) * 100
drift_raw["basis_bps"] = (pd.to_numeric(drift_raw["markPriceTwap"]) - drift_raw["oracle"]) / drift_raw["oracle"] * 10000
ev = drift_raw.join(hourly_liq, how="left")
ev["liq_count"] = ev["liq_count"].fillna(0)
ev_w = ev.loc["2026-11-24":"2026-12-17"].asfreq("1h")
ev_w["liq_count"] = ev_w["liq_count"].fillna(0)

print("\nCascade hours exact values:")
for ts, row in ev[ev["liq_count"] >= 10].iterrows():
    print(f"  {ts}: count={int(row['liq_count'])}, oracle=${row['oracle']:.2f}, ret_1h={row['ret_1h']:.2f}%, basis={row['basis_bps']:.2f} bps")

fig, ax1 = plt.subplots(figsize=(10, 3.8))
ax1.bar(ev_w.index, ev_w["liq_count"], width=0.05, color="#d62728", alpha=0.85, label="Hourly Liquidations")
ax1.axhline(10, color="black", lw=0.8, ls="--", label="Cascade Threshold (10/hr)")
ax1.set_ylabel("Liquidation Count (events/hr)", color="#d62728")
ax1.set_title("Drift Protocol SOL-PERP Hourly Liquidations and Oracle Price (Nov 24 – Dec 17, 2026)")

ax2 = ax1.twinx()
ax2.plot(ev_w.index, ev_w["oracle"], color="#1f77b4", lw=1.1, label="SOL Oracle Price ($)")
ax2.spines["top"].set_visible(False)
ax2.set_ylabel("SOL Oracle Price (USD)", color="#1f77b4")
ax1.xaxis.set_major_locator(mdates.DayLocator(interval=4))
ax1.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))

lines1, labels1 = ax1.get_legend_handles_labels()
lines2, labels2 = ax2.get_legend_handles_labels()
ax1.legend(lines1 + lines2, labels1 + labels2, loc="upper right", frameon=False)

plt.tight_layout()
plt.savefig(os.path.join(FIG_DIR, "fig4_h4_cascades.png"), bbox_inches="tight")
plt.close()
print("Saved 4 figures to", FIG_DIR)
