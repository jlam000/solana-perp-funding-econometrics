import os
import time
import requests
import pandas as pd
from _paths import ROOT_DIR, RAW_DIR

ARCHIVE_DIR = os.path.join(ROOT_DIR, "data", "archive")
os.makedirs(ARCHIVE_DIR, exist_ok=True)

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "SolanaDerivativesResearch/1.0"})


def _safe_get(url, params=None, timeout=15):
    try:
        r = SESSION.get(url, params=params, timeout=timeout)
        if r.status_code != 200:
            print(f"[WARN] GET {url} returned HTTP {r.status_code}: {r.text[:160]}")
            return None
        return r.json()
    except Exception as e:
        print(f"[WARN] GET {url} failed: {e}")
        return None


def _upsert_csv(filename: str, new_df: pd.DataFrame, dedup_cols: list[str], sort_col: str):
    if new_df.empty:
        return
    arch_path = os.path.join(ARCHIVE_DIR, filename)
    raw_path = os.path.join(RAW_DIR, filename)

    frames = []
    if os.path.exists(arch_path):
        frames.append(pd.read_csv(arch_path))
    elif os.path.exists(raw_path):
        # Seed archive from initial Dec 17 raw snapshot on first run
        frames.append(pd.read_csv(raw_path))
    frames.append(new_df)

    merged = pd.concat(frames, ignore_index=True)
    for col in dedup_cols:
        if col in merged.columns:
            merged[col] = merged[col].astype(str)
    merged = merged.drop_duplicates(subset=[c for c in dedup_cols if c in merged.columns], keep="last")
    if sort_col in merged.columns:
        merged = merged.sort_values(sort_col)
    merged.to_csv(arch_path, index=False)
    print(f"[OK] {filename}: {len(merged)} total rows archived")


def archive_drift():
    data = _safe_get("https://data.velocity.exchange/market/SOL-PERP/fundingRates", {"limit": 200})
    if data:
        rows = data.get("records", data.get("data", []))
        if rows:
            df = pd.DataFrame(rows)
            _upsert_csv("drift_funding.csv", df, ["ts", "txSig"], "ts")

    liq = _safe_get("https://data.velocity.exchange/stats/liquidations", {"limit": 200})
    if liq:
        rows = liq.get("records", liq.get("data", []))
        if rows:
            df = pd.DataFrame(rows)
            _upsert_csv("drift_liquidations.csv", df, ["txSig", "txSigIndex", "liquidationId"], "ts")


def archive_binance():
    data = _safe_get("https://fapi.binance.com/fapi/v1/fundingRate", {"symbol": "SOLUSDT", "limit": 100})
    if isinstance(data, list) and data:
        df = pd.DataFrame(data)
        df["timestamp"] = pd.to_datetime(df["fundingTime"], unit="ms", utc=True).astype(str)
        df["fundingRate"] = df["fundingRate"].astype(float)
        df["markPrice"] = pd.to_numeric(df.get("markPrice"), errors="coerce")
        _upsert_csv("binance_funding.csv", df, ["timestamp"], "timestamp")

    oi = _safe_get("https://fapi.binance.com/futures/data/openInterestHist", {"symbol": "SOLUSDT", "period": "1d", "limit": 30})
    if isinstance(oi, list) and oi:
        df = pd.DataFrame(oi)
        df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True).astype(str)
        _upsert_csv("binance_oi_1d.csv", df, ["timestamp"], "timestamp")


def archive_bybit():
    data = _safe_get("https://api.bybit.com/v5/market/funding/history", {"category": "linear", "symbol": "SOLUSDT", "limit": 100})
    if data and data.get("retCode") == 0:
        rows = data["result"]["list"]
        if rows:
            df = pd.DataFrame(rows)
            df["timestamp"] = pd.to_datetime(df["fundingRateTimestamp"].astype(int), unit="ms", utc=True).astype(str)
            df["fundingRate"] = df["fundingRate"].astype(float)
            _upsert_csv("bybit_funding.csv", df, ["timestamp"], "timestamp")

    oi = _safe_get("https://api.bybit.com/v5/market/open-interest", {"category": "linear", "symbol": "SOLUSDT", "intervalTime": "1d", "limit": 30})
    if oi and oi.get("retCode") == 0:
        rows = oi["result"]["list"]
        if rows:
            df = pd.DataFrame(rows)
            df["timestamp"] = pd.to_datetime(df["timestamp"].astype(int), unit="ms", utc=True).astype(str)
            _upsert_csv("bybit_oi_1d.csv", df, ["timestamp"], "timestamp")


def archive_okx():
    data = _safe_get("https://www.okx.com/api/v5/public/funding-rate-history", {"instId": "SOL-USDT-SWAP", "limit": 100})
    if data and data.get("code") == "0":
        rows = data["data"]
        if rows:
            df = pd.DataFrame(rows)
            df["timestamp"] = pd.to_datetime(df["fundingTime"].astype(int), unit="ms", utc=True).astype(str)
            df["fundingRate"] = df["fundingRate"].astype(float)
            df["realizedRate"] = pd.to_numeric(df.get("realizedRate"), errors="coerce")
            _upsert_csv("okx_funding.csv", df, ["timestamp"], "timestamp")


if __name__ == "__main__":
    archive_drift()
    time.sleep(0.2)
    archive_binance()
    time.sleep(0.2)
    archive_bybit()
    time.sleep(0.2)
    archive_okx()
