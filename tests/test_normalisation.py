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


def test_deepened_journal_tables_and_figures():
    tab_dir = ROOT / "data" / "tables"
    t6 = pd.read_csv(tab_dir / "table6_archive_oos_amm_inventory.csv")
    inv_b = t6[t6["spec"].str.contains("Contemp. Mark-Oracle Basis.*amm_inv_k", regex=True)].iloc[0]
    assert inv_b["p_val"] < 1e-30 and inv_b["n_obs"] >= 800

    t7 = pd.read_csv(tab_dir / "table7_intraday_settlement_clock.csv")
    hg = t7[(t7["panel"] == "Hourly_Granger_Causality") & (t7["tau_or_relation"].str.contains("basis_bps -> ann"))]
    assert (hg["t_or_p"] < 0.005).any()

    t8 = pd.read_csv(tab_dir / "table8_carry_arbitrage_backtest.csv").set_index("strategy")
    assert t8.loc["CEX BN-BB Always-On Carry (10 bps Taker)", "cagr_pct"] < -10.0
    assert t8.loc["Drift-CEX Static Short-Drift (10 bps Taker)", "sharpe"] > 5.0

    t9 = pd.read_csv(tab_dir / "table9_liquidation_severity_bots.csv")
    kh = t9[t9["panel"] == "Keeper_Bot_Concentration"].iloc[0]
    assert kh["margin_freed_or_t"] > 1500.0
    assert (ROOT / "figures" / "fig5_amm_skew_carry_backtest.png").exists()
