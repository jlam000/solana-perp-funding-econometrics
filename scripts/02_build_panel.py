import os
import pandas as pd
import numpy as np

from _paths import RAW_DIR, PROCESSED_DIR

# 1. Inspect Drift funding scale
drift = pd.read_csv(os.path.join(RAW_DIR, "drift_funding.csv"))
print("Drift columns:", list(drift.columns))
print(drift[["ts", "fundingRate", "oraclePriceTwap", "markPriceTwap"]].head(3))

# Drift API fundingRate is in 1e-9 precision or decimal? Let's check magnitude:
fr_raw = pd.to_numeric(drift["fundingRate"], errors="coerce")
print("Drift fundingRate raw min/median/max:", fr_raw.min(), fr_raw.median(), fr_raw.max())
# Also check oraclePriceTwap
op_raw = pd.to_numeric(drift["oraclePriceTwap"], errors="coerce")
print("Drift oraclePriceTwap raw median:", op_raw.median())

drift["timestamp"] = pd.to_datetime(drift["ts"], unit="s", utc=True).dt.floor("h")
# In Drift Protocol, fundingRate in FundingRateRecord is denominated in quote (USDC) per base (1 SOL) per hour.
# Dividing by oraclePriceTwap converts it to a dimensionless hourly funding rate.
drift["mark_price"] = pd.to_numeric(drift.get("markPriceTwap"), errors="coerce")
drift["index_price"] = pd.to_numeric(drift.get("oraclePriceTwap"), errors="coerce")
drift["funding_rate_1h"] = fr_raw / drift["index_price"]

drift["periods_per_day"] = 24
drift["funding_rate_ann"] = drift["funding_rate_1h"] * 24 * 365
drift["venue"] = "Drift"
drift_panel = drift[["timestamp", "venue", "funding_rate_1h", "funding_rate_ann", "periods_per_day", "mark_price", "index_price"]].rename(columns={"funding_rate_1h": "funding_rate"})
drift_panel = drift_panel.drop_duplicates(subset=["timestamp", "venue"])

# 2. Binance
bn = pd.read_csv(os.path.join(RAW_DIR, "binance_funding.csv"))
bn["timestamp"] = pd.to_datetime(bn["timestamp"], utc=True).dt.floor("h")
bn["periods_per_day"] = 3
bn["funding_rate_ann"] = bn["fundingRate"] * 3 * 365
bn["venue"] = "Binance"
bn["mark_price"] = pd.to_numeric(bn.get("markPrice"), errors="coerce")
bn["index_price"] = np.nan
bn_panel = bn[["timestamp", "venue", "fundingRate", "funding_rate_ann", "periods_per_day", "mark_price", "index_price"]].rename(columns={"fundingRate": "funding_rate"})

# 3. Bybit
bb = pd.read_csv(os.path.join(RAW_DIR, "bybit_funding.csv"))
bb["timestamp"] = pd.to_datetime(bb["timestamp"], utc=True).dt.floor("h")
bb["periods_per_day"] = 3
bb["funding_rate_ann"] = bb["fundingRate"] * 3 * 365
bb["venue"] = "Bybit"
bb["mark_price"] = np.nan
bb["index_price"] = np.nan
bb_panel = bb[["timestamp", "venue", "fundingRate", "funding_rate_ann", "periods_per_day", "mark_price", "index_price"]].rename(columns={"fundingRate": "funding_rate"})

# 4. OKX
okx = pd.read_csv(os.path.join(RAW_DIR, "okx_funding.csv"))
okx["timestamp"] = pd.to_datetime(okx["timestamp"], utc=True).dt.floor("h")
okx["periods_per_day"] = 3
okx["funding_rate_ann"] = okx["fundingRate"] * 3 * 365
okx["venue"] = "OKX"
okx["mark_price"] = np.nan
okx["index_price"] = np.nan
okx_panel = okx[["timestamp", "venue", "fundingRate", "funding_rate_ann", "periods_per_day", "mark_price", "index_price"]].rename(columns={"fundingRate": "funding_rate"})

panel = pd.concat([bn_panel, bb_panel, okx_panel, drift_panel], ignore_index=True)
panel = panel.sort_values(["timestamp", "venue"]).reset_index(drop=True)
panel.to_csv(os.path.join(PROCESSED_DIR, "tidy_panel.csv"), index=False)

print("\n--- Tidy Panel Summary ---")
for v, g in panel.groupby("venue"):
    print(f"{v:10s}: n={len(g):4d}, start={g['timestamp'].min()}, end={g['timestamp'].max()}, mean_ann={g['funding_rate_ann'].mean()*100:.2f}%, std_ann={g['funding_rate_ann'].std()*100:.2f}%")
