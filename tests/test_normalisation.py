from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
PANEL_PATH = ROOT / "data" / "processed" / "tidy_panel.csv"
DRIFT_RAW_PATH = ROOT / "data" / "raw" / "drift_funding.csv"


def test_panel_schema_and_counts():
    df = pd.read_csv(PANEL_PATH)
    expected_cols = {
        "timestamp",
        "venue",
        "funding_rate",
        "funding_rate_ann",
        "periods_per_day",
        "mark_price",
        "index_price",
    }
    assert expected_cols.issubset(df.columns)
    counts = df["venue"].value_counts().to_dict()
    assert counts["Binance"] == 1000
    assert counts["Bybit"] == 1000
    assert counts["OKX"] == 280
    assert counts["Drift"] == 711


def test_funding_period_normalisation():
    df = pd.read_csv(PANEL_PATH)
    cex = df[df["venue"].isin(["Binance", "Bybit", "OKX"])]
    drift = df[df["venue"] == "Drift"]
    assert (cex["periods_per_day"] == 3).all()
    assert (drift["periods_per_day"] == 24).all()

    recomputed = df["funding_rate"] * df["periods_per_day"] * 365.0
    assert np.allclose(df["funding_rate_ann"], recomputed, atol=1e-12)


def test_drift_quote_oracle_scaling():
    """Verify Drift quote-denominated fundingRate was divided by oraclePriceTwap."""
    df = pd.read_csv(PANEL_PATH)
    drift = df[df["venue"] == "Drift"]
    raw = pd.read_csv(DRIFT_RAW_PATH)

    # Mean annualised rate should be ~8.9% p.a., never >100% p.a. from unscaled quote units
    assert 0.0 < drift["funding_rate_ann"].mean() < 0.25
    assert drift["funding_rate_ann"].abs().max() < 1.5

    # Check explicit sample row reconciliation
    sample = raw.iloc[0]
    expected_1h = float(sample["fundingRate"]) / float(sample["oraclePriceTwap"])
    ts = pd.to_datetime(sample["ts"], unit="s", utc=True).floor("h")
    matched = drift[pd.to_datetime(drift["timestamp"], utc=True) == ts]
    assert len(matched) == 1
    assert np.isclose(matched["funding_rate"].iloc[0], expected_1h, rtol=1e-6)
