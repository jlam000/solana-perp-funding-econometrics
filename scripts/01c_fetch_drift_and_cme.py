import json
import os
import time
import requests
import pandas as pd

from _paths import RAW_DIR as DATA_DIR
os.makedirs(DATA_DIR, exist_ok=True)
SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "SolanaDerivativesResearch/1.0"})

def fetch_drift_funding(max_pages=30):
    all_rows = []
    next_page = None
    for i in range(max_pages):
        url = "https://data.velocity.exchange/market/SOL-PERP/fundingRates"
        params = {"limit": 750}
        if next_page:
            params["page"] = next_page
        r = SESSION.get(url, params=params, timeout=15)
        if r.status_code != 200:
            print(f"Drift funding error page {i}: {r.status_code} {r.text[:200]}")
            break
        data = r.json()
        rows = data.get("records", data.get("data", []))
        if not rows:
            break
        all_rows.extend(rows)
        meta = data.get("meta", {})
        next_page = meta.get("nextPage")
        if not next_page:
            break
        time.sleep(0.15)
    df = pd.DataFrame(all_rows)
    if not df.empty:
        df.to_csv(os.path.join(DATA_DIR, "drift_funding.csv"), index=False)
        ts_col = "ts" if "ts" in df.columns else df.columns[0]
        print(f"Drift funding: {len(df)} rows, cols={list(df.columns)[:8]}, ts range={df[ts_col].min()} to {df[ts_col].max()}")
    else:
        print("Drift funding: 0 rows")
    return df

def fetch_drift_liquidations(max_pages=10):
    all_rows = []
    next_page = None
    for i in range(max_pages):
        url = "https://data.velocity.exchange/stats/liquidations"
        params = {"limit": 750}
        if next_page:
            params["page"] = next_page
        r = SESSION.get(url, params=params, timeout=15)
        if r.status_code != 200:
            print(f"Drift liq error: {r.status_code} {r.text[:200]}")
            break
        data = r.json()
        rows = data.get("records", data.get("data", []))
        if not rows:
            break
        all_rows.extend(rows)
        next_page = data.get("meta", {}).get("nextPage")
        if not next_page:
            break
        time.sleep(0.15)
    df = pd.DataFrame(all_rows)
    if not df.empty:
        df.to_csv(os.path.join(DATA_DIR, "drift_liquidations.csv"), index=False)
        print(f"Drift liquidations: {len(df)} rows, cols={list(df.columns)[:8]}")
    else:
        print("Drift liquidations: 0 rows")
    return df

def fetch_binance_oi():
    url = "https://fapi.binance.com/futures/data/openInterestHist"
    r = SESSION.get(url, params={"symbol": "SOLUSDT", "period": "1d", "limit": 500}, timeout=15)
    if r.status_code == 200:
        df = pd.DataFrame(r.json())
        df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True)
        df.to_csv(os.path.join(DATA_DIR, "binance_oi_1d.csv"), index=False)
        print(f"Binance OI 1d: {len(df)} rows, {df['timestamp'].min()} to {df['timestamp'].max()}")
    else:
        print(f"Binance OI error: {r.status_code} {r.text[:200]}")

def fetch_bybit_oi():
    url = "https://api.bybit.com/v5/market/open-interest"
    r = SESSION.get(url, params={"category": "linear", "symbol": "SOLUSDT", "intervalTime": "1d", "limit": 200}, timeout=15)
    if r.status_code == 200 and r.json().get("retCode") == 0:
        df = pd.DataFrame(r.json()["result"]["list"])
        df["timestamp"] = pd.to_datetime(df["timestamp"].astype(int), unit="ms", utc=True)
        df.to_csv(os.path.join(DATA_DIR, "bybit_oi_1d.csv"), index=False)
        print(f"Bybit OI 1d: {len(df)} rows, {df['timestamp'].min()} to {df['timestamp'].max()}")
    else:
        print(f"Bybit OI error: {r.status_code} {r.text[:200]}")

def fetch_cme_sol():
    # Try Yahoo Finance SOL=F (CME Solana Futures)
    url = "https://query1.finance.yahoo.com/v8/finance/chart/SOL=F"
    r = SESSION.get(url, params={"range": "1y", "interval": "1d"}, timeout=15)
    if r.status_code == 200:
        res = r.json()["chart"]["result"][0]
        ts = res["timestamp"]
        q = res["indicators"]["quote"][0]
        df = pd.DataFrame({
            "timestamp": pd.to_datetime(ts, unit="s", utc=True),
            "open": q["open"],
            "high": q["high"],
            "low": q["low"],
            "close": q["close"],
            "volume": q["volume"],
        })
        df.to_csv(os.path.join(DATA_DIR, "cme_sol_futures_1d.csv"), index=False)
        print(f"CME SOL=F 1d: {len(df)} rows, {df['timestamp'].min()} to {df['timestamp'].max()}")
    else:
        print(f"CME SOL=F error: {r.status_code} {r.text[:200]}")

if __name__ == "__main__":
    fetch_drift_funding(max_pages=25)
    fetch_drift_liquidations(max_pages=10)
    fetch_binance_oi()
    fetch_bybit_oi()
    fetch_cme_sol()
