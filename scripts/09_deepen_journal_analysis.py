"""
Step 9 (Paper #1 Deepening): Extended Archive OOS Validation & vAMM Inventory Microstructure,
Intraday (1h) CEX Settlement-Clock Event Study, Net-of-Fee Cross-Venue Carry Backtest,
and Liquidation Loss Severity, Liquidator Bot HHI & Post-Cascade Basis Recovery.
"""
from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd
import scipy.stats as st
import statsmodels.api as sm
from statsmodels.tsa.stattools import grangercausalitytests

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
ARCHIVE_DIR = ROOT / "data" / "archive"
PROC_DIR = ROOT / "data" / "processed"
TAB_DIR = ROOT / "data" / "tables"


def hac_ols(y: pd.Series, X: pd.DataFrame, lags: int = 6) -> dict:
    sub = pd.concat([y, X], axis=1).replace([np.inf, -np.inf], np.nan).dropna()
    yv = sub.iloc[:, 0].astype(float)
    Xv = sm.add_constant(sub.iloc[:, 1:].astype(float), has_constant="add")
    res = sm.OLS(yv, Xv).fit(cov_type="HAC", cov_kwds={"maxlags": lags})
    return {
        "n": int(res.nobs),
        "r2": float(res.rsquared),
        "params": {
            k: {
                "coef": float(res.params[k]),
                "se": float(res.bse[k]),
                "t": float(res.tvalues[k]),
                "p": float(res.pvalues[k]),
            }
            for k in res.params.index
        },
    }


def load_best_csv(name: str) -> pd.DataFrame:
    p_arch = ARCHIVE_DIR / name
    p_raw = RAW_DIR / name
    df_a = pd.read_csv(p_arch) if p_arch.exists() else pd.DataFrame()
    df_r = pd.read_csv(p_raw) if p_raw.exists() else pd.DataFrame()
    return df_a if len(df_a) >= len(df_r) else df_r


def build_extended_series():
    bn = load_best_csv("binance_funding.csv")
    bb = load_best_csv("bybit_funding.csv")
    ok = load_best_csv("okx_funding.csv")
    dr = load_best_csv("drift_funding.csv")
    kl = pd.read_csv(RAW_DIR / "binance_klines_8h.csv")

    bn["ts_utc"] = pd.to_datetime(bn["fundingTime"], unit="ms", utc=True).dt.floor("h")
    bn["ann"] = bn["fundingRate"].astype(float) * 3.0 * 365.0 * 100.0

    bb["ts_utc"] = pd.to_datetime(bb["fundingRateTimestamp"], unit="ms", utc=True).dt.floor("h")
    bb["ann"] = bb["fundingRate"].astype(float) * 3.0 * 365.0 * 100.0

    ok["ts_utc"] = pd.to_datetime(ok["fundingTime"], unit="ms", utc=True).dt.floor("h")
    ok["ann"] = ok["fundingRate"].astype(float) * 3.0 * 365.0 * 100.0

    dr["ts_utc"] = pd.to_datetime(dr["ts"], unit="s", utc=True).dt.floor("h")
    dr = dr.sort_values("ts_utc").drop_duplicates("ts_utc", keep="last").reset_index(drop=True)
    dr["funding_1h"] = dr["fundingRate"].astype(float) / dr["oraclePriceTwap"].astype(float)
    dr["ann"] = dr["funding_1h"] * 24.0 * 365.0 * 100.0
    dr["basis_bps"] = ((dr["markPriceTwap"] - dr["oraclePriceTwap"]) / dr["oraclePriceTwap"]) * 10000.0
    dr["abs_basis_bps"] = dr["basis_bps"].abs()
    dr["amm_inv_k"] = dr["baseAssetAmountWithAmm"].astype(float) / 1000.0
    dr["ret_1h_pct"] = np.log(dr["oraclePriceTwap"].astype(float) / dr["oraclePriceTwap"].astype(float).shift(1)) * 100.0

    bn_s = bn.groupby("ts_utc")["ann"].mean().rename("Binance")
    bb_s = bb.groupby("ts_utc")["ann"].mean().rename("Bybit")
    ok_s = ok.groupby("ts_utc")["ann"].mean().rename("OKX")
    cex = pd.concat([bn_s, bb_s, ok_s], axis=1).sort_index()
    cex["CEX_mean"] = cex[["Binance", "Bybit", "OKX"]].mean(axis=1)

    kl["ts_utc"] = pd.to_datetime(kl["open_time"], unit="ms", utc=True).dt.floor("h")
    kl = kl.sort_values("ts_utc").drop_duplicates("ts_utc")
    kl["sol_ret_8h"] = np.log(kl["close"].astype(float) / kl["close"].astype(float).shift(1)) * 100.0
    kl["rv_7d_pct"] = kl["sol_ret_8h"].rolling(21, min_periods=14).std() * np.sqrt(3.0 * 365.0)

    return cex, dr, kl


def run_oos_archive_and_amm(cex: pd.DataFrame, dr: pd.DataFrame) -> pd.DataFrame:
    rows = []
    # Align 8h CEX_mean against Drift (extended archive goes beyond Dec 17 08:00 to Dec 23!)
    dr_idx = dr.set_index("ts_utc")
    aligned = cex.join(dr_idx[["ann", "basis_bps", "amm_inv_k"]].rename(columns={"ann": "Drift"}), how="inner").dropna(subset=["CEX_mean", "Drift"]).sort_index()
    aligned["spread"] = aligned["Drift"] - aligned["CEX_mean"]
    aligned["d_spread"] = aligned["spread"].diff()
    aligned["lag_spread"] = aligned["spread"].shift(1)

    # Split: In-Sample (<= 2026-12-17 08:00) vs Extended Full Archive (<= 2026-12-23) vs OKX OOS Dec 17..23
    in_samp = aligned[aligned.index <= "2026-12-17 08:00:00+00:00"]
    oos_only = aligned[aligned.index > "2026-12-17 08:00:00+00:00"]

    for lbl, sub in [
        ("ECM Baseline (Nov 16 - Dec 17)", in_samp),
        ("ECM Extended Archive (Nov 16 - Dec 23)", aligned),
        ("Pure OOS Tail Window (Dec 17 - Dec 23)", oos_only),
    ]:
        res = hac_ols(sub["d_spread"], sub[["lag_spread"]], lags=3)
        lam = res["params"]["lag_spread"]["coef"]
        hl_h = float(-np.log(2) / np.log(1 + lam) * 8.0) if -1 < lam < 0 else np.nan
        rows.append({
            "panel": "Archive_OOS_ECM",
            "spec": lbl,
            "mean_spread_or_coef": float(sub["spread"].mean()),
            "lam_or_se": lam,
            "t_stat": res["params"]["lag_spread"]["t"],
            "p_val": res["params"]["lag_spread"]["p"],
            "half_life_h_or_r2": hl_h,
            "n_obs": len(sub),
        })

    # Hourly Microstructure Model on N=847 archive hours: predict Drift funding change & next-hour funding
    h = dr.sort_values("ts_utc").copy()
    h["d_funding_next"] = h["ann"].shift(-1) - h["ann"]
    h["funding_next"] = h["ann"].shift(-1)
    h["rv_6h_pct"] = h["ret_1h_pct"].rolling(6, min_periods=4).std()
    h["basis_lag1"] = h["basis_bps"]
    h["abs_basis"] = h["abs_basis_bps"]

    for lbl, ycol, xcols in [
        ("Drift Next-1h Funding Level (% p.a.)", "funding_next", ["basis_bps", "amm_inv_k", "ret_1h_pct", "rv_6h_pct"]),
        ("Drift Next-1h Funding Change (% p.a.)", "d_funding_next", ["ann", "basis_bps", "amm_inv_k", "ret_1h_pct"]),
        ("Drift Contemp. Mark-Oracle Basis (bps)", "basis_bps", ["amm_inv_k", "ret_1h_pct", "rv_6h_pct"]),
    ]:
        res = hac_ols(h[ycol], h[xcols], lags=6)
        for v in xcols:
            pr = res["params"][v]
            rows.append({
                "panel": "Hourly_AMM_Microstructure",
                "spec": f"{lbl} | {v}",
                "mean_spread_or_coef": pr["coef"],
                "lam_or_se": pr["se"],
                "t_stat": pr["t"],
                "p_val": pr["p"],
                "half_life_h_or_r2": res["r2"],
                "n_obs": res["n"],
            })

    return pd.DataFrame(rows)


def run_intraday_settlement_clock(cex: pd.DataFrame, dr: pd.DataFrame) -> pd.DataFrame:
    # Map every hourly Drift obs into settlement cycle position tau in {-3, -2, -1, 0, +1, +2, +3, +4}
    # around CEX settlement hours {00, 08, 16} UTC
    h = dr.sort_values("ts_utc").copy()
    h["hour"] = h["ts_utc"].dt.hour
    # Nearest settlement hour distance in [-3, +4]: mod 8 in {0,1,2,3,4,5,6,7} -> map 5->-3, 6->-2, 7->-1
    mod8 = h["hour"] % 8
    h["tau_h"] = np.where(mod8 <= 4, mod8, mod8 - 8)
    h["nearest_settle_ts"] = h["ts_utc"] - pd.to_timedelta(h["tau_h"], unit="h")

    cex_valid = cex[["CEX_mean"]].dropna().copy()
    cex_valid["prev_cex_ts"] = cex_valid.index
    h = h.merge(cex_valid[["CEX_mean"]].rename(columns={"CEX_mean": "cex_at_settle"}),
                left_on="nearest_settle_ts", right_index=True, how="inner")
    h["abs_diff_to_settle"] = (h["ann"] - h["cex_at_settle"]).abs()
    h["abs_d_funding"] = h["ann"].diff().abs()

    rows = []
    # Event profile across tau_h = -3 .. +4
    for tau, gt in h.groupby("tau_h"):
        rows.append({
            "panel": "Settlement_Clock_Event_Profile",
            "tau_or_relation": f"tau={int(tau):+d}h",
            "val_1_mean": float(gt["abs_diff_to_settle"].mean()),
            "val_2_jump_or_f": float(gt["abs_d_funding"].mean()),
            "val_3_basis": float(gt["abs_basis_bps"].mean()),
            "t_or_p": np.nan,
            "n_obs": len(gt),
        })

    # Test Pre-Settlement (-2h, -1h) vs Settlement+Post (0h, +1h) vs Mid-Cycle (+2h..+4h)
    pre_s = h[h["tau_h"].isin([-2, -1])]["abs_diff_to_settle"]
    at_s = h[h["tau_h"].isin([0, 1])]["abs_diff_to_settle"]
    t_st, p_st = st.ttest_ind(pre_s.dropna(), at_s.dropna(), equal_var=False)
    rows.append({
        "panel": "Pre_vs_Post_Settlement_Convergence",
        "tau_or_relation": "|Drift - CEX| Pre(-2..-1h) vs At/Post(0..+1h)",
        "val_1_mean": float(pre_s.mean()),
        "val_2_jump_or_f": float(at_s.mean()),
        "val_3_basis": float(at_s.mean() - pre_s.mean()),
        "t_or_p": float(p_st),
        "n_obs": int(len(pre_s) + len(at_s)),
    })

    # High-Frequency Hourly Granger Causality (Basis <-> Drift Funding & Oracle Return -> Drift Funding)
    import io, contextlib
    g_sub = h[["ann", "basis_bps", "ret_1h_pct"]].dropna().copy()
    for caused, causing in [("ann", "basis_bps"), ("basis_bps", "ann"), ("ann", "ret_1h_pct")]:
        with contextlib.redirect_stdout(io.StringIO()):
            gc = grangercausalitytests(g_sub[[caused, causing]], maxlag=6)
        for lag in [1, 3, 6]:
            f_val, p_val = gc[lag][0]["ssr_ftest"][0], gc[lag][0]["ssr_ftest"][1]
            rows.append({
                "panel": "Hourly_Granger_Causality",
                "tau_or_relation": f"{causing} -> {caused} (Lag {lag}h)",
                "val_1_mean": float(f_val),
                "val_2_jump_or_f": float(p_val),
                "val_3_basis": np.nan,
                "t_or_p": float(p_val),
                "n_obs": len(g_sub),
            })

    return pd.DataFrame(rows)


def run_carry_arbitrage_backtest(cex: pd.DataFrame, dr: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Causal 8h delta-neutral funding carry backtest:
      Leg A: CEX-CEX Dispersion (Binance vs Bybit, N=1,007 8h intervals)
      Leg B: Drift vs CEX Structural Carry (N=106 8h intervals)
      Fee regimes: Institutional Taker (10 bps round-trip per entry/exit leg swap) vs Maker Rebate (0 bps)
    """
    rows = []

    # --- A. CEX-CEX (BN vs BB) Dispersion Carry ---
    cx = cex[["Binance", "Bybit"]].dropna().copy()
    cx["spread_pct_ann"] = cx["Binance"] - cx["Bybit"]  # positive => Short BN / Long BB collects spread!
    # 8h carry per period = spread_pct_ann / 100 / (3*365)
    scale_8h = 1.0 / (100.0 * 3.0 * 365.0)
    cx["s_lag1"] = cx["spread_pct_ann"].shift(1)
    cx["next_carry_short_bn"] = cx["spread_pct_ann"] * scale_8h
    cx = cx.dropna(subset=["s_lag1"]).copy()

    def eval_carry(signal_pos: np.ndarray, gross_unit_carry: np.ndarray, fee_rt_bps: float, periods_per_yr: float, lbl: str):
        # Position weight in {-1, 0, +1}; trade occurs whenever |pos_t - pos_{t-1}| > 0
        # Half-RT fee per position flip of size 1 (=0.0005 for 10bps RT = 5bps entry + 5bps exit)
        one_way = (fee_rt_bps / 2.0) / 10000.0
        pos_prev = np.concatenate([[0.0], signal_pos[:-1]])
        turnover = np.abs(signal_pos - pos_prev)
        net_r = signal_pos * gross_unit_carry - one_way * turnover
        eq = np.cumprod(1.0 + net_r)
        yrs = len(net_r) / periods_per_yr
        cagr = float((eq[-1] ** (1.0 / yrs) - 1.0) * 100.0) if yrs > 0 else np.nan
        ann_vol = float(net_r.std(ddof=1) * np.sqrt(periods_per_yr) * 100.0)
        sharpe = float((net_r.mean() / max(net_r.std(ddof=1), 1e-12)) * np.sqrt(periods_per_yr))
        peak = np.maximum.accumulate(eq)
        max_dd = float(((eq / peak) - 1.0).min() * 100.0)
        trades = int((turnover > 0).sum())
        rows.append({
            "strategy": lbl,
            "n_8h_bars": len(net_r),
            "active_pct": float((np.abs(signal_pos) > 0).mean() * 100.0),
            "trades": trades,
            "fee_rt_bps": fee_rt_bps,
            "cagr_pct": cagr,
            "ann_vol_pct": ann_vol,
            "sharpe": sharpe,
            "max_dd_pct": max_dd,
            "final_wealth": float(eq[-1]),
        })
        return eq

    # Dynamic sign flip when |s_lag1| > thresh
    pos_cex_always = np.sign(cx["s_lag1"].to_numpy())
    pos_cex_10pct = np.where(cx["s_lag1"].abs() > 10.0, np.sign(cx["s_lag1"]), 0.0)
    gross_cex = cx["next_carry_short_bn"].to_numpy()

    eq_cex_taker = eval_carry(pos_cex_always, gross_cex, 10.0, 1095.0, "CEX BN-BB Always-On Carry (10 bps Taker)")
    eq_cex_maker = eval_carry(pos_cex_always, gross_cex, 0.0, 1095.0, "CEX BN-BB Always-On Carry (0 bps Maker)")
    eq_cex_th_t = eval_carry(pos_cex_10pct, gross_cex, 10.0, 1095.0, "CEX BN-BB >10% p.a. Gated (10 bps Taker)")
    eq_cex_th_m = eval_carry(pos_cex_10pct, gross_cex, 0.0, 1095.0, "CEX BN-BB >10% p.a. Gated (0 bps Maker)")

    # --- B. Drift vs CEX Carry (Extended Nov 16 - Dec 23) ---
    dr_idx = dr.set_index("ts_utc")
    dc = cex[["CEX_mean"]].join(dr_idx[["ann"]].rename(columns={"ann": "Drift"}), how="inner").dropna().sort_index()
    dc["spread_pct_ann"] = dc["Drift"] - dc["CEX_mean"]  # positive => Short Drift / Long CEX!
    dc["s_lag1"] = dc["spread_pct_ann"].shift(1)
    dc["next_carry"] = dc["spread_pct_ann"] * scale_8h
    dc = dc.dropna(subset=["s_lag1"]).copy()

    pos_dr_static = np.ones(len(dc))
    pos_dr_gate = np.where(dc["s_lag1"] > 5.0, 1.0, 0.0)
    gross_dr = dc["next_carry"].to_numpy()

    eq_dr_stat_t = eval_carry(pos_dr_static, gross_dr, 10.0, 1095.0, "Drift-CEX Static Short-Drift (10 bps Taker)")
    eq_dr_stat_m = eval_carry(pos_dr_static, gross_dr, 0.0, 1095.0, "Drift-CEX Static Short-Drift (0 bps Maker)")
    eq_dr_gate_t = eval_carry(pos_dr_gate, gross_dr, 10.0, 1095.0, "Drift-CEX >5% p.a. Gated (10 bps Taker)")
    eq_dr_gate_m = eval_carry(pos_dr_gate, gross_dr, 0.0, 1095.0, "Drift-CEX >5% p.a. Gated (0 bps Maker)")

    # Save CEX equity curves for clean multi-panel comparison
    curves = pd.DataFrame({
        "ts_utc": cx.index,
        "CEX_AlwaysOn_Taker10bps": eq_cex_taker,
        "CEX_AlwaysOn_Maker0bps": eq_cex_maker,
        "CEX_Gated10pct_Taker10bps": eq_cex_th_t,
        "CEX_Gated10pct_Maker0bps": eq_cex_th_m,
    })
    return pd.DataFrame(rows), curves


def run_liquidation_severity_bots(dr: pd.DataFrame) -> pd.DataFrame:
    # Load richest liquidation archive
    liq = load_best_csv("drift_liquidations.csv")
    liq["ts_utc"] = pd.to_datetime(liq["ts"], unit="s", utc=True)
    liq["hr_utc"] = liq["ts_utc"].dt.floor("h")

    rows = []
    # 1. Event type & financial severity breakdown
    for ltype, g in liq.groupby("liquidationType"):
        # Compute IF fees and shortfall payments cleanly
        if_fee = g["liquidatePerp_ifFee"].fillna(0.0) + g["liquidateSpot_ifFee"].fillna(0.0)
        bank_pay = g["perpBankruptcy_ifPayment"].fillna(0.0) + g["spotBankruptcy_ifPayment"].fillna(0.0)
        rows.append({
            "panel": "Liquidation_Type_Severity",
            "group_or_k": str(ltype),
            "count_or_ret": len(g),
            "users_or_basis": int(g["user"].nunique()),
            "margin_req_or_fund": float(g["marginRequirement"].sum()),
            "margin_freed_or_t": float(g["marginFreed"].sum()),
            "if_flow_or_p": float(if_fee.sum() + bank_pay.sum()),
        })

    # 2. Liquidator Keeper Bot HHI concentration
    bot_counts = liq["liquidator"].value_counts()
    bot_shares = (bot_counts / len(liq)) * 100.0
    bot_hhi = float((bot_shares ** 2).sum())
    rows.append({
        "panel": "Keeper_Bot_Concentration",
        "group_or_k": f"Top1={str(bot_counts.index[0])[:8]}.. ({bot_shares.iloc[0]:.1f}%)",
        "count_or_ret": len(liq),
        "users_or_basis": int(len(bot_counts)),
        "margin_req_or_fund": float(bot_shares.iloc[:3].sum()),  # Top-3 bot share %
        "margin_freed_or_t": bot_hhi,
        "if_flow_or_p": int(liq["user"].nunique()),
    })

    # 3. Post-Cascade Basis & Funding Trajectory (k = -4h .. +6h) across >=10/hr cascade hours
    hr_cnt = liq.groupby("hr_utc").size()
    casc_hrs = sorted(hr_cnt[hr_cnt >= 10].index)
    h = dr.sort_values("ts_utc").set_index("ts_utc")
    ev_recs = []
    for ch in casc_hrs:
        for k in range(-4, 7):
            t_k = ch + pd.Timedelta(hours=k)
            if t_k in h.index:
                r = h.loc[t_k]
                ev_recs.append({
                    "k": k,
                    "ret_1h_pct": float(r["ret_1h_pct"]),
                    "abs_basis_bps": float(r["abs_basis_bps"]),
                    "ann_pct": float(r["ann"]),
                })
    ev = pd.DataFrame(ev_recs)
    for k, gk in ev.groupby("k"):
        rows.append({
            "panel": "Cascade_Hour_Event_Path",
            "group_or_k": f"k={int(k):+d}h",
            "count_or_ret": float(gk["ret_1h_pct"].mean()),
            "users_or_basis": float(gk["abs_basis_bps"].mean()),
            "margin_req_or_fund": float(gk["ann_pct"].mean()),
            "margin_freed_or_t": float(gk["abs_basis_bps"].median()),
            "if_flow_or_p": len(gk),
        })

    return pd.DataFrame(rows)


def main():
    TAB_DIR.mkdir(parents=True, exist_ok=True)
    cex, dr, kl = build_extended_series()
    print(f"Loaded Extended Archives: Drift={len(dr)}h ({dr['ts_utc'].min()} .. {dr['ts_utc'].max()}), CEX={len(cex)} 8h bars")

    t6 = run_oos_archive_and_amm(cex, dr)
    t6.to_csv(TAB_DIR / "table6_archive_oos_amm_inventory.csv", index=False)
    print("\n=== [1] ARCHIVE OOS EXTENSION (847h) & vAMM INVENTORY MICROSTRUCTURE ===")
    print(t6.to_string(index=False))

    t7 = run_intraday_settlement_clock(cex, dr)
    t7.to_csv(TAB_DIR / "table7_intraday_settlement_clock.csv", index=False)
    print("\n=== [2] INTRADAY SETTLEMENT-CLOCK EVENT STUDY & HOURLY GRANGER ===")
    print(t7.to_string(index=False))

    t8, curves = run_carry_arbitrage_backtest(cex, dr)
    t8.to_csv(TAB_DIR / "table8_carry_arbitrage_backtest.csv", index=False)
    curves.to_csv(PROC_DIR / "carry_equity_curves.csv", index=False)
    print("\n=== [3] NET-OF-FEE FUNDING CARRY ARBITRAGE BACKTEST (TAKER 10bps vs MAKER 0bps) ===")
    print(t8.to_string(index=False))

    t9 = run_liquidation_severity_bots(dr)
    t9.to_csv(TAB_DIR / "table9_liquidation_severity_bots.csv", index=False)
    print("\n=== [4] LIQUIDATION SEVERITY, KEEPER BOT HHI & CASCADE EVENT RECOVERY ===")
    print(t9.to_string(index=False))

    print("\n[OK] All 4 Paper #1 deepened tables saved to data/tables/.")


if __name__ == "__main__":
    main()
