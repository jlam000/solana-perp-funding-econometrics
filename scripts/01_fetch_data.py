import json
import os
import time
from datetime import datetime, timezone
import requests
import pandas as pd

from _paths import RAW_DIR as DATA_DIR
os.makedirs(DATA_DIR, exist_ok=True)

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "SolanaDerivativesResearch/1.0"})

def fetch_json(url, params=None, timeout=15):
    try:
        r = SESSION.get(url, params=params, timeout=timeout)
        return r.status_code, r.json() if r.status_code == 200 else r.text[:300]
    except Exception as e:
        return -1, str(e)

def fetch_binance_funding(pages=2):
    all_rows = []
    end_time = None
    for _ in range(pages):
        params = {"symbol": "SOLUSDT", "limit": 1000}
        if end_time:
            params["endTime"] = end_time
        code, data = fetch_json("https://fapi.binance.com/fapi/v1/fundingRate", params)
        if code != 200 or not data:
            print(f"Binance funding error: {code} {data}")
            break
        all_rows.extend(data)
        earliest = min(int(x["fundingTime"]) for x in data)
        end_time = earliest - 1
        time.sleep(0.2)
    df = pd.DataFrame(all_rows)
    if not df.empty:
        df["timestamp"] = pd.to_datetime(df["fundingTime"], unit="ms", utc=True)
        df["fundingRate"] = df["fundingRate"].astype(float)
        df["markPrice"] = pd.to_numeric(df.get("markPrice"), errors="coerce")
        df = df.drop_duplicates(subset=["timestamp"]).sort_values("timestamp")
        df.to_csv(os.path.join(DATA_DIR, "binance_funding.csv"), index=False)
    print(f"Binance funding: {len(df)} rows, {df['timestamp'].min()} to {df['timestamp'].max()}" if not df.empty else "Binance funding: 0 rows")
    return df

def fetch_bybit_funding(pages=5):
    all_rows = []
    end_time = None
    for _ in range(pages):
        params = {"category": "linear", "symbol": "SOLUSDT", "limit": 200}
        if end_time:
            params["endTime"] = end_time
        code, data = fetch_json("https://api.bybit.com/v5/market/funding/history", params)
        if code != 200 or data.get("retCode") != 0:
            print(f"Bybit funding error: {code} {data}")
            break
        rows = data["result"]["list"]
        if not rows:
            break
        all_rows.extend(rows)
        earliest = min(int(x["fundingRateTimestamp"]) for x in rows)
        end_time = earliest - 1
        time.sleep(0.2)
    df = pd.DataFrame(all_rows)
    if not df.empty:
        df["timestamp"] = pd.to_datetime(df["fundingRateTimestamp"].astype(int), unit="ms", utc=True)
        df["fundingRate"] = df["fundingRate"].astype(float)
        df = df.drop_duplicates(subset=["timestamp"]).sort_values("timestamp")
        df.to_csv(os.path.join(DATA_DIR, "bybit_funding.csv"), index=False)
    print(f"Bybit funding: {len(df)} rows, {df['timestamp'].min()} to {df['timestamp'].max()}" if not df.empty else "Bybit funding: 0 rows")
    return df

def fetch_okx_funding(pages=10):
    all_rows = []
    after = None
    for _ in range(pages):
        params = {"instId": "SOL-USDT-SWAP", "limit": 100}
        if after:
            params["after"] = after
        code, data = fetch_json("https://www.okx.com/api/v5/public/funding-rate-history", params)
        if code != 200 or data.get("code") != "0":
            print(f"OKX funding error: {code} {data}")
            break
        rows = data["data"]
        if not rows:
            break
        all_rows.extend(rows)
        earliest = min(int(x["fundingTime"]) for x in rows)
        after = str(earliest)
        time.sleep(0.2)
    df = pd.DataFrame(all_rows)
    if not df.empty:
        df["timestamp"] = pd.to_datetime(df["fundingTime"].astype(int), unit="ms", utc=True)
        df["fundingRate"] = df["fundingRate"].astype(float)
        df["realizedRate"] = pd.to_numeric(df.get("realizedRate"), errors="coerce")
        df = df.drop_duplicates(subset=["timestamp"]).sort_values("timestamp")
        df.to_csv(os.path.join(DATA_DIR, "okx_funding.csv"), index=False)
    print(f"OKX funding: {len(df)} rows, {df['timestamp'].min()} to {df['timestamp'].max()}" if not df.empty else "OKX funding: 0 rows")
    return df

def fetch_binance_klines(limit=1000):
    params = {"symbol": "SOLUSDT", "interval": "8h", "limit": limit}
    code, data = fetch_json("https://fapi.binance.com/fapi/v1/klines", params)
    if code == 200 and isinstance(data, list):
        cols = ["open_time", "open", "high", "low", "close", "volume", "close_time", "quote_volume", "trades", "taker_buy_base", "taker_buy_quote", "ignore"]
        df = pd.DataFrame(data, columns=cols)
        df["timestamp"] = pd.to_datetime(df["open_time"], unit="ms", utc=True)
        for c in ["open", "high", "low", "close", "volume", "quote_volume"]:
            df[c] = df[c].astype(float)
        df.to_csv(os.path.join(DATA_DIR, "binance_klines_8h.csv"), index=False)
        print(f"Binance 8h klines: {len(df)} rows, {df['timestamp'].min()} to {df['timestamp'].max()}")
        return df
    print(f"Binance klines error: {code} {data}")
    return pd.DataFrame()

def test_onchain_endpoints():
    print("\n--- Testing On-Chain Endpoints ---")
    for url in [
        "https://data.velocity.exchange/stats/markets",
        "https://data.velocity.exchange/openapi.json",
        "https://api.mainnet-beta.solana.com",
    ]:
        if "solana.com" in url:
            try:
                r = SESSION.post(url, json={"jsonrpc": "2.0", "id": 1, "method": "getHealth"}, timeout=10)
                print(f"POST {url} -> {r.status_code}: {r.text[:200]}")
            except Exception as e:
                print(f"POST {url} -> ERROR: {e}")
        else:
            code, data = fetch_json(url)
            if code == 200:
                s = json.dumps(data)[:250] if isinstance(data, (dict, list)) else str(data)[:250]
                print(f"GET {url} -> 200: {s}...")
            else:
                print(f"GET {url} -> {code}: {data}")

if __name__ == "__main__":
    fetch_binance_funding(pages=2)
    fetch_bybit_funding(pages=5)
    fetch_okx_funding(pages=10)
    fetch_binance_klines(limit=1000)
    test_onchain_endpoints()
