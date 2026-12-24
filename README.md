# Funding-Rate Dispersion and Basis Dynamics Across Centralised and On-Chain Perpetual Futures: Evidence from Solana

**Author:** Dr. Tsz Leung Lam (Independent Researcher, Hong Kong)  
**Working Paper:** [paper/PAPER.pdf](paper/PAPER.pdf) · [paper/PAPER.md](paper/PAPER.md)  
**JEL Classification:** G12, G13, G14

---

## Overview

This repository contains the data, econometric pipeline, unit tests, and manuscript source for an empirical microstructure study comparing Solana (`SOL`) perpetual futures across centralised exchanges (**Binance**, **Bybit**, **OKX**) and Solana's primary on-chain perpetual venue (**Drift Protocol** via the Velocity Data API).

All hypotheses (**H1–H4**) were pre-registered prior to data estimation, and all null, negative, and data-gated results are reported transparently.

### Summary of Findings

| Hypothesis | Empirical Test & Sample | Headline Result |
|---|---|---|
| **H1 (Lead-Lag & vAMM Microstructure)** | Drift vs. CEX composite ($N=89$ baseline; $N=106$ / $847\text{h}$ extended archive through Dec 23) | Spread averages $+6.77\%$ p.a. ($+6.57\%$ ext.) and mean-reverts rapidly ($\lambda = -0.5308$, half-life **$7.33\text{h}$**; **$2.89\text{h}$** OOS Dec 17–23). Drift's `amm_inv_k` shifts mark-oracle basis by $+40.45\text{ bps/1k SOL}$ ($t = +16.48$, $R^2 = 0.745$); hourly Granger (`1h`) resolves strong basis $\leftrightarrow$ funding causality ($p = 0.00031$). |
| **H2 (Dispersion Drivers & Carry Backtest)** | $\|\text{BN} - \text{BB}\|$ ($N=1,007$ carry bars) & `Drift–CEX` ($N=105$) | Mean dispersion $4.93\%$ p.a., stationary (ADF $= -10.80$), $\phi = 0.2885$, linked to 7d RV ($p = 0.0335$). Out-of-sample backtest: `10 bps` taker crossing yields **`-34.36%` CAGR** on CEX dispersion vs. **`+1.31%` CAGR (`+6.57` SR)** at `0 bps` maker; static Short-Drift earns **`+6.16%` CAGR (`+11.40` SR)** even net of taker fees. |
| **H3 (CME Basis Cointegration)** | `SOL=F` public REST check | **Untested:** historical CME SOL futures settlements unavailable via public REST (1 row returned). |
| **H4 (Liquidation Cascades & Keeper HHI)** | Drift on-chain liquidations ($N=530$ events; $\ge 10$/hr rule) | Identifies 6 cascade hours (`-1.274%` mean 1h ret, $p = 7.59 \times 10^{-6}$; `3.4x` wider basis `17.18 bps`) followed by `-2.09%` `k=+1h` aftershocks; `77` keeper bots show `2,256` HHI (`41.3%` top bot, `71.3%` Top 3). |

### Economic Significance
A $4.93\%$ p.a. mean CEX dispersion ($\approx 1.35\text{ bps/day}$) requires **$7.4\text{ days}$** to break even on conservative $10\text{ bps}$ two-leg taker fees—yet $\phi = 0.2885$ implies $71\%$ of a dispersion shock decays within a single 8-hour settlement. Cross-venue CEX funding dispersion is therefore transient noise for taker arbitrageurs.

---

## Key Figures

![Drift-CEX Spread and Cross-Correlation](figures/fig2_h1_spread_and_ccf.png)
![Drift Hourly Liquidations and Oracle Price](figures/fig4_h4_cascades.png)

---

## Repository Structure

```text
solana-perp-funding-econometrics/
├── README.md
├── LICENSE                    # MIT License
├── requirements.txt           # Python dependencies
├── run_all.py                 # Reproduces panel, tests, figures, and paper from data/raw/
├── paper/
│   ├── PAPER.pdf              # SSRN-formatted working paper
│   ├── PAPER.docx             # Word export
│   └── PAPER.md               # Markdown manuscript
├── data/
│   ├── raw/                   # Raw public REST snapshots (fetched 2026-12-17)
│   └── processed/
│       └── tidy_panel.csv     # Period- and unit-normalised panel
├── scripts/
│   ├── _paths.py
│   ├── 01_fetch_data.py       # Binance, Bybit, OKX funding & klines
│   ├── 01c_fetch_drift_and_cme.py  # Drift funding/liquidations & CEX OI
│   ├── 02_build_panel.py      # 8h vs 1h & Drift quote/oracle normalisation
│   ├── 03_econometrics.py     # Pre-registered H1-H4 tests (Newey-West HAC)
│   ├── 04_robustness.py       # 8h-averaged Drift & Binance-OKX checks
│   ├── 05_full_diagnostics.py # Gap audits, VAR(1) IRF, Mann-Whitney cascade tests
│   ├── 09_deepen_journal_analysis.py # Extended 847h OOS, vAMM skew, 1h Granger, carry backtest & keeper HHI
│   ├── 06_make_figures.py     # Publication figures (figures/*.png)
│   └── 07_export_paper.py     # Exports paper/PAPER.docx and paper/PAPER.pdf
├── tests/
│   └── test_normalisation.py  # Pytest invariants on funding normalisation
└── figures/                   # Generated PNG charts
```

---

## Quickstart & Replication

```bash
# 1. Create environment & install packages
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 2. Verify funding-rate normalisation invariants
pytest

# 3. Reproduce panel, econometric tables, figures, and paper exports from snapshot data
python run_all.py
```

To re-fetch live public REST data from scratch (optional; note public rolling windows shift over time):
```bash
python scripts/01_fetch_data.py
python scripts/01c_fetch_drift_and_cme.py
```

---

## Disclaimer
The views, code, and empirical analysis in this repository are solely those of the author in an independent research capacity and do not represent those of any current or former employer.
