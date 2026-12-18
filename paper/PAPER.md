# Funding-Rate Dispersion and Basis Dynamics Across Centralised and On-Chain Perpetual Futures: Evidence from Solana

**Dr. Tsz Leung Lam**  
*Independent Researcher, Hong Kong*  
December 2026 · *SSRN Working Paper*

---

## Abstract

We investigate whether Solana's on-chain perpetual futures venues price funding independently of centralised exchanges (CEXs) or passively inherit CEX funding with a lag, and whether cross-venue funding dispersion constitutes a compensable risk premium or transient noise. Using a period-normalised panel of 8-hour centralised funding rates (Binance, Bybit, OKX; up to $N = 1{,}000$ settlements, January–December 2026) and hourly on-chain funding rates from Drift Protocol (`SOL-PERP` via the Velocity Data API; $N = 711$ hours, November–December 2026), we test four pre-registered hypotheses. First (**H1**), over 89 aligned 8-hour settlements, Drift exhibits a statistically significant unconditional funding premium of $+6.77\%$ p.a. over the CEX composite ($t = 3.486$, $p = 7.67 \times 10^{-4}$), and the Drift–CEX spread mean-reverts rapidly with an error-correction speed of $\lambda = -0.5270$ (Newey-West HAC SE $= 0.1326$, $p = 0.0001$), implying a half-life of **7.4 hours** (**11.8 hours** when using 8-hour-averaged Drift rates, $\lambda = -0.3746$, $p = 1.27 \times 10^{-5}$). However, bidirectional Granger causality tests are insignificant at the 8-hour sampling frequency ($p = 0.4268$ for CEX $\to$ Drift; $p = 0.7108$ for Drift $\to$ CEX). Second (**H2**), centralised cross-venue dispersion ($|\text{Binance} - \text{Bybit}|$, $N = 979$) averages $4.93\%$ p.a. (median $3.66\%$ p.a.), is strongly stationary (ADF $= -10.80$, $p = 2.06 \times 10^{-19}$) with moderate persistence ($\phi = 0.2885$, HAC SE $= 0.0707$), and increases significantly with 7-day realised volatility ($\beta_{\text{RV}} = 0.0407$, HAC SE $= 0.0191$, $p = 0.0335$). That volatility sensitivity does not hold in the shorter 93-day $|\text{Binance} - \text{OKX}|$ subsample ($p = 0.6290$), and open-interest concentration (HHI) enters with a negative coefficient ($\beta_{\text{HHI}} = -0.4845$, $p = 0.0015$) over the 30-day overlapping OI window, contradicting our pre-registered prediction. Economic-significance analysis demonstrates that $4.93\%$ p.a. ($\approx 1.35\text{ bps/day}$) requires $7.4$ days of uninterrupted spread persistence to break even on conservative $10\text{ bps}$ two-leg taker fees, confirming that CEX funding dispersion is transient noise for taker execution. Third (**H3**), cointegration with CME SOL futures remains **untested** because historical CME settlement prices are unavailable via public REST. Fourth (**H4**), applying a pre-registered threshold ($\ge 10$ liquidations/hour) to 530 on-chain Drift liquidation events identifies six cascade hours, characterised by strictly negative 1-hour returns (mean $-1.274\%$ vs. $-0.020\%$ in non-cascade hours, Mann-Whitney $p = 7.59 \times 10^{-6}$) and widened mark-oracle basis ($17.18\text{ bps}$ vs. $5.00\text{ bps}$, $p = 8.65 \times 10^{-8}$), though cross-venue propagation speed relative to CEXs cannot be tested without tick-level CEX liquidation timestamps.

**JEL Classification:** G12, G13, G14  
**Keywords:** Perpetual futures, funding rates, Solana, Drift Protocol, market microstructure, liquidation cascades, basis trading  
**Replication Code & Data:** `https://github.com/jlam000/solana-perp-funding-econometrics`

*Disclaimer: The views and analysis in this paper are solely those of the author in an independent research capacity and do not represent those of any current or former employer.*

---

## 1. Introduction

Perpetual futures contracts have no expiration date. Instead of converging to spot at maturity through physical or cash settlement, perpetuals anchor their mark price to an underlying spot index through periodic funding payments exchanged between long and short position holders. In economic substance, perpetual funding rates perform the exact function of overnight repo rates, FX forward points, and cross-currency basis swaps in traditional fixed-income, currencies, and commodities (FICC) markets: they clear imbalances in leveraged directional demand across fragmented balance sheets.

This paper examines whether Solana's on-chain perpetual futures ecosystem prices that funding leg independently of centralised exchanges (CEXs), or whether on-chain venues passively inherit CEX funding rates with an execution or oracle lag—and whether the resulting cross-venue spread represents a compensable risk premium or transient microstructure noise.

### 1.1 Rationale and Research Design Context

The design choices in this paper reflect a deliberate professional context that should be stated plainly rather than implied. The author is a derivatives professional based in Hong Kong with years of experience in FICC derivatives (rates, FX, and credit) sales and trading at a bank, holding a completed Doctor of Business Administration (DBA), and executing a staged transition toward crypto derivatives and proprietary trading. Four considerations motivate this specific study:

1. **Transferable economic edge:** Basis trading, funding carry, initial/maintenance margin architecture, and forced liquidation mechanics are the substance of crypto derivatives. While smart-contract settlement and on-chain blockspace replace prime-brokerage clearinghouses, the arbitrage bounds and balance-sheet constraints are structurally identical to traditional derivatives desks.
2. **Why Solana:** Unlike most Layer-1 blockchains where derivatives activity is either dormant or purely off-chain, Solana hosts active on-chain perpetual futures protocols—most notably Drift Protocol and Jupiter Perps—alongside deep centralised SOL markets on Binance, Bybit, and OKX. This makes a CEX-versus-on-chain comparison an empirical question answerable with public data rather than rhetoric.
3. **Pre-registered rigour over directional thesis:** This paper is not a bullish thesis on SOL. It is an empirical microstructure instrument built around pre-registered hypotheses, replicable public-data scripts, and explicit reporting of null, negative, and untested results.
4. **Operational forcing function:** Evaluating cross-venue funding requires reconciling settlement conventions, oracle TWAPs, quote-versus-percentage funding units, and liquidation instructions—precisely the institutional plumbing that differentiates practitioners from tourists.

---

## 2. Institutional Plumbing and Literature Review

### 2.1 Centralised vs. On-Chain Funding Architecture

Comparing perpetual funding rates across CEXs and Solana on-chain venues requires careful attention to two institutional details that, if mishandled, silently corrupt empirical estimates:

1. **Funding-period mismatch:** Binance (`SOLUSDT`), Bybit (`SOLUSDT`), and OKX (`SOL-USDT-SWAP`) settle funding every 8 hours (`00:00`, `08:00`, and `16:00` UTC; `periods_per_day = 3`). Drift Protocol (`SOL-PERP`) settles funding **hourly** (`periods_per_day = 24`) based on the trailing 1-hour TWAP difference between its virtual/orderbook mark price and its Pyth-backed oracle index price. Applying an 8-hour multiplier to a 1-hour rate—or vice versa—distorts annualised yields by a factor of $8\times$. Throughout this study, every rate is normalised to its native settlement cadence before annualising via:
   $$r_{\text{ann}} = r_{\text{period}} \times \text{periods\_per\_day} \times 365.$$
2. **Quote-denominated vs. dimensionless funding units:** Centralised REST APIs report `fundingRate` as a dimensionless fraction of notional value (e.g., `0.0001` $= 1\text{ bp}$ per 8 hours $\approx 10.95\%$ p.a.). By contrast, Drift Protocol's on-chain `FundingRateRecord` (exposed via the Velocity Data API) reports `fundingRate` in **quote currency (USDC) per base unit (1 SOL) per hour**. For example, at a raw `fundingRate` of `0.000712` USDC/SOL/hour and an `oraclePriceTwap` of `$56.9250`, treating `0.000712` as a dimensionless rate yields a spurious $623.7\%$ p.a. Dividing by `oraclePriceTwap` converts the payment into a dimensionless hourly rate ($0.000712 / 56.9250 = 1.251 \times 10^{-5}$ per hour, or $10.96\%$ p.a.), reconciling directly with CEX funding levels.

The empirical investigation was initially motivated by a single live cross-venue snapshot on 2026-12-17 at 23:20 HKT (SOL index $\approx$ \$57.40), where Binance `SOLUSDT` quoted $10.95\%$ p.a. ($0.010000\%$/8h), OKX `SOL-USDT-SWAP` quoted $8.69\%$ p.a. ($0.007936\%$/8h), and Bybit `SOLUSDT` quoted $8.10\%$ p.a. ($0.007401\%$/8h)—a $2.85\%$ p.a. Binance–Bybit spread on the same underlying asset in the same hour. As noted in our pre-registration, a single snapshot is not a finding; extending that snapshot into a multi-venue time series is the empirical task of this paper.

### 2.2 Literature Review and the Remaining Gap

The academic literature on cryptocurrency perpetual futures spans three core areas:

- **No-arbitrage perpetual pricing:** He, Manela, Ross, and von Wachter (2022) develop a random-maturity arbitrage framework to derive frictionless no-arbitrage prices and trading-cost bounds for perpetual futures, documenting substantial Sharpe ratios for basis-arbitrage strategies net of exchange fees alongside strong cross-sectional comovement in mispricings driven by arbitrage capital constraints. Ackerer, Hugonnier, and Jermann (2024) derive explicit closed-form no-arbitrage prices for linear, inverse, and quanto perpetuals in continuous and discrete time, proving that the perpetual price equals the risk-neutral expectation of the spot price sampled at a random stopping time governed by the funding-anchoring intensity.
- **DeFi liquidations and systemic fragility:** Lehar and Parlour (2022) model decentralized liquidation mechanisms and demonstrate how automated collateral auctions and AMM inventory rebalancing generate price-impact feedback loops during market stress, creating systemic fragility across linked venues.
- **Cross-venue CEX–DEX market microstructure:** Recent empirical microstructure work acknowledges fragmented cross-venue execution—specifically, an existing microstructure corpus already ships a *"Solana CEX-versus-DEX spread tape"* capturing spot and perpetual price discrepancies across venues.

**The gap that remains undone:** While the existence of a *"Solana CEX-versus-DEX spread tape"* establishes that price spreads across Solana venues are observable, **formal funding-rate and basis econometrics on Solana's on-chain perpetuals remain undone**. Specifically, existing work has not (i) quantified the error-correction speed and half-life of on-chain SOL funding relative to CEX composites after exact unit and period normalisation, (ii) tested whether cross-venue funding dispersion is persistent and driven by realised volatility and open-interest concentration, or (iii) examined hourly liquidation-cascade clustering and mark-oracle basis dislocations using on-chain Drift liquidation records.

---

## 3. Data and Coverage

### 3.1 Data Sources and Extraction

All datasets were collected on 2026-12-17 directly from public, unauthenticated REST endpoints (no API keys or paid aggregators). Table 1 reports exact coverage, sampling frequencies, observation counts, and gap audits.

| Venue / Series | Type | Source Endpoint | Freq | Sample Window (UTC) | Actual / Expected | Missing |
|---|---|---|---|---|---|---|
| **Binance** (`SOLUSDT`) | CEX Perp | `fapi.binance.com/fapi/v1/fundingRate` | 8h | 2026-01-18 08:00 – 2026-12-17 08:00 | 1,000 / 1,000 | 0 |
| **Bybit** (`SOLUSDT`) | CEX Perp | `api.bybit.com/v5/market/funding/history` | 8h | 2026-01-18 08:00 – 2026-12-17 08:00 | 1,000 / 1,000 | 0 |
| **OKX** (`SOL-USDT-SWAP`) | CEX Perp | `okx.com/api/v5/public/funding-rate-history` | 8h | 2026-09-15 08:00 – 2026-12-17 08:00 | 280 / 280 | 0 |
| **Drift** (`SOL-PERP`) | On-Chain | `data.velocity.exchange/market/SOL-PERP/fundingRates` | 1h | 2026-11-16 16:00 – 2026-12-17 15:00 | 711 / 744 | 33 |
| **Binance Klines** | CEX Perp | `fapi.binance.com/fapi/v1/klines` | 8h | 2026-01-18 08:00 – 2026-12-17 08:00 | 1,000 / 1,000 | 0 |
| **Binance OI** | CEX Perp | `fapi.binance.com/futures/data/openInterestHist` | 1d | 2026-11-18 00:00 – 2026-12-17 00:00 | 30 / 30 | 0 |
| **Bybit OI** | CEX Perp | `api.bybit.com/v5/market/open-interest` | 1d | 2026-06-01 00:00 – 2026-12-17 00:00 | 200 / 200 | 0 |
| **Drift Liquidations** | On-Chain | `data.velocity.exchange/stats/liquidations` | Event | 2026-11-25 03:00 – 2026-12-16 18:00 | 530 events | — |

### 3.2 Endpoint Resolution, Exclusions, and Gap Audit

- **Drift Data API resolution:** The legacy hostname `data.api.drift.trade` does not resolve via DNS. Consulting Drift's current documentation stack confirmed that historical funding and liquidation records are served by `data.velocity.exchange` (`limit=750` maximum per page). Across the 744 hours between `2026-11-16 16:00` and `2026-12-17 15:00` UTC, 711 hourly `FundingRateRecord` entries are present and 33 hours are missing (95.6% coverage), reflecting hours when on-chain funding crank instructions did not emit a record (notably following the November 25 liquidation/bankruptcy spike).
- **Jupiter Perps exclusion:** `perps-api.jup.ag/v1/positions` returned HTTP 400. More fundamentally, Jupiter's core JLP markets (`SOL`, `ETH`, `BTC`) operate a peer-to-pool utilization **borrow fee** rather than a two-sided orderbook funding rate, making it structurally non-comparable to CEX and Drift funding panels without arbitrary conversion assumptions. It is excluded rather than imputed.
- **CME SOL futures (`SOL=F`):** Querying Yahoo Finance for `SOL=F` returned only a single observation (`2026-12-17`), providing no historical settlement series.
- **DefiLlama exclusion:** DefiLlama's `/overview/derivatives` endpoint requires a paid Pro subscription (HTTP 402) and was not used.
- **Survivorship bias caveat:** Several Solana perpetual venues have launched, rebranded, or ceased operations over 2022–2026; our on-chain panel reflects the surviving primary orderbook/vAMM venue (Drift/Velocity) and should not be extrapolated to defunct protocols without survival adjustment.

### 3.3 Descriptive Statistics

Table 2 summarises annualised funding rates across all four venues in `data/processed/tidy_panel.csv`.

| Venue | $N$ | Mean (% p.a.) | Median (% p.a.) | Std Dev (% p.a.) | Min (% p.a.) | Max (% p.a.) |
|---|---|---|---|---|---|---|
| **Binance** (`SOLUSDT`) | 1,000 | -0.45% | 1.18% | 10.21% | -75.79% | 10.95% |
| **Bybit** (`SOLUSDT`) | 1,000 | 0.03% | 1.02% | 9.55% | -54.36% | 10.95% |
| **OKX** (`SOL-USDT-SWAP`) | 280 | 2.92% | 3.81% | 6.82% | -27.79% | 10.95% |
| **Drift** (`SOL-PERP`) | 711 | 8.92% | 10.95% | 15.19% | -78.11% | 74.81% |

Over the full January–December 2026 sample, CEX funding averages near zero (Binance $-0.45\%$ p.a., Bybit $+0.03\%$ p.a.) with a pronounced upper clamp at $+10.95\%$ p.a. (corresponding to the $+0.01\%$/8h default interest-rate anchor) and deep negative excursions down to $-75.79\%$ p.a. during sell-offs. Over the November–December 2026 window, Drift exhibits substantially higher mean funding ($+8.92\%$ p.a.) and wider tails ($-78.11\%$ to $+74.81\%$ p.a.). Figure 1 displays the full CEX history (Panel A) and the overlapping November–December Drift vs. CEX composite window (Panel B).

![Figure 1: Centralised and On-Chain SOL Perpetual Annualised Funding Rates](../figures/fig1_funding_timeseries.png)

---

## 4. Pre-Registered Hypotheses and Econometric Methodology

All four hypotheses were pre-registered prior to empirical estimation. Following our Option A scope protocol, **H1 and H2** form the core funding-rate econometric tests, **H3** is retained and documented as untested due to public data unavailability, and **H4** is evaluated as an on-chain liquidation-cascade event study on Drift.

### 4.1 H1: On-Chain vs. CEX Lead-Lag and Mean Reversion

Let $r_{t}^{\text{CEX}}$ denote the equal-weighted mean annualised funding rate across Binance, Bybit, and OKX at 8-hour settlement timestamp $t \in \{00:00, 08:00, 16:00\text{ UTC}\}$, and let $r_{t}^{\text{Drift}}$ denote Drift's annualised hourly funding rate aligned to the same 8-hour timestamps ($N = 89$ overlapping observations, 2026-11-16 to 2026-12-17). We define the cross-venue spread as:
$$S_t = r_{t}^{\text{Drift}} - r_{t}^{\text{CEX}}.$$
We estimate:
1. **Lead-lag cross-correlations:** $\rho(k) = \text{Corr}(r_{t}^{\text{CEX}}, r_{t+k}^{\text{Drift}})$ for $k \in \{-4, \dots, +4\}$ 8-hour periods ($k > 0$ implies CEX leads Drift).
2. **Bidirectional Granger causality:** $F$-tests at lags 1, 2, and 3 for $r^{\text{CEX}} \to r^{\text{Drift}}$ and $r^{\text{Drift}} \to r^{\text{CEX}}$.
3. **Error-correction model (ECM):**
   $$\Delta S_t = \alpha + \lambda S_{t-1} + \varepsilon_t,$$
   estimated via OLS with Newey-West heteroskedasticity- and autocorrelation-consistent (HAC) standard errors (`maxlags = 3`). The implied half-life is $t_{1/2} = -\ln(2) / \ln(1 + \lambda)$ periods ($\times 8$ hours). As a robustness check against intra-8-hour timing effects, we re-estimate the ECM using the **8-hour arithmetic mean** of Drift's hourly rates ($N = 90$). We also estimate a bivariate VAR(1) on $[r_{t}^{\text{Drift}}, r_{t}^{\text{CEX}}]'$ to trace the orthogonalised impulse response.

### 4.2 H2: Cross-Venue Dispersion Persistence and Drivers

Over the long CEX sample ($N = 979$ after 21-period volatility burn-in), we measure cross-venue funding dispersion as:
$$D_t = \left| r_{t}^{\text{Binance}} - r_{t}^{\text{Bybit}} \right|.$$
We test stationarity via Augmented Dickey-Fuller (ADF) and persistence via an AR(1) specification $D_t = \mu + \phi D_{t-1} + u_t$ with Newey-West HAC standard errors (`maxlags = 6`). We then regress dispersion on 7-day annualised realised volatility ($\text{RV}_{7d,t}$, computed from rolling 21-period 8-hour log returns of Binance `SOLUSDT` klines scaled by $\sqrt{3 \times 365}$; mean $58.92\%$, median $57.77\%$, range $22.73\%$–$129.76\%$) and, over the 30-day window where both Binance and Bybit daily open interest are available ($N = 30$ days; Binance mean OI \$570.4M, Bybit mean OI \$341.0M), the two-venue open-interest Herfindahl-Hirschman Index:
$$\text{HHI}_t = \left(\frac{\text{OI}_{t}^{\text{Binance}}}{\text{OI}_{t}^{\text{tot}}}\right)^2 + \left(\frac{\text{OI}_{t}^{\text{Bybit}}}{\text{OI}_{t}^{\text{tot}}}\right)^2,$$
which averages $0.5350$ (range $0.5112$–$0.5697$, std $0.0197$). For robustness, we repeat the persistence and volatility regressions on $|\text{Binance} - \text{OKX}|$ ($N = 280$) and on the 4-venue cross-sectional standard deviation including Drift ($N = 89$).

### 4.3 H3: CME SOL Futures Basis Cointegration

Pre-registered as Engle-Granger / Johansen cointegration between CME SOL futures basis and perpetual funding spread. Retained in pre-registration; **untested** due to lack of historical CME settlement prices on public REST.

### 4.4 H4: On-Chain Liquidation Cascades

We pre-register a cascade-identification rule prior to inspecting the liquidation timestamps: **any 1-hour UTC bucket on Drift Protocol with $\ge 10$ liquidation events is classified as a cascade hour.** We evaluate hourly 1-hour log returns ($r_{1h} = \ln(\text{oracle}_t / \text{oracle}_{t-1})$) and absolute mark-oracle basis ($|\text{mark}_t - \text{oracle}_t| / \text{oracle}_t \times 10{,}000\text{ bps}$) during cascade hours versus non-cascade hours using one-sided Mann-Whitney $U$ tests.

---

## 5. Empirical Results

### 5.1 H1: On-Chain Funding Mean-Reverts Rapidly Despite Zero 8-Hour Granger Causality

Over the 89 aligned 8-hour observations (`2026-11-16 16:00` to `2026-12-17 08:00` UTC), Drift's aligned funding rate averages $7.38\%$ p.a. (std $18.35\%$) versus $0.61\%$ p.a. (std $6.91\%$) for the CEX composite. The resulting spread $S_t = \text{Drift}_t - \text{CEX\_mean}_t$ has a positive mean of **$+6.77\%$ p.a.** (median $+8.88\%$ p.a., std $18.32\%$, min $-68.98\%$, max $+46.26\%$), significantly different from zero ($t = 3.486$, $p = 7.67 \times 10^{-4}$), and is stationary (ADF $= -3.8933$, $p = 0.0021$).

Table 3 reports the lead-lag, Granger causality, and error-correction estimates.

| Test / Specification | Estimate / Stat | HAC SE | $p$-value | Interpretation |
|---|---|---|---|---|
| Cross-correlation $k = -2$ (16h) | $r = -0.0777$ | — | — | No Drift lead |
| Cross-correlation $k = -1$ (8h) | $r = +0.0458$ | — | — | No Drift lead |
| Cross-correlation $k = 0$ (contemp.) | $r = +0.1937$ | — | — | Peak contemporaneous co-movement |
| Cross-correlation $k = +1$ (8h) | $r = +0.1684$ | — | — | Weak 8h lag from CEX to Drift |
| Cross-correlation $k = +2$ (16h) | $r = +0.0920$ | — | — | Decays rapidly |
| Granger: CEX $\to$ Drift (Lag 1 / 2 / 3) | $F = 0.638 / 0.511 / 0.581$ | — | $0.427 / 0.602 / 0.629$ | Not significant at 8h frequency |
| Granger: Drift $\to$ CEX (Lag 1 / 2 / 3) | $F = 0.138 / 0.570 / 0.491$ | — | $0.711 / 0.568 / 0.689$ | Not significant at 8h frequency |
| **Spread ECM** ($\lambda$, point-in-time, $N=89$) | $\lambda = -0.5270$ | $0.1326$ | $0.0001$ | **$t = -3.974$; half-life $= 7.4$ hours** |
| **Robustness ECM** ($\lambda$, 8h-avg Drift, $N=90$) | $\lambda = -0.3746$ | $0.0858$ | $1.27 \times 10^{-5}$ | **$t = -4.366$; half-life $= 11.8$ hours** |

In a bivariate VAR(1) on $[r_{t}^{\text{Drift}}, r_{t}^{\text{CEX}}]'$, the coefficient on lagged CEX funding in the Drift equation is $+0.2051$, generating an impulse response of $[0, 0.2051, 0.1867, 0.1270, 0.0765, 0.0430, 0.0231]$ over horizons $h = 0 \dots 6$. Taken together, **H1 receives partial support**: the Drift–CEX spread exhibits strong, rapid mean reversion toward its $+6.77\%$ p.a. equilibrium premium with a half-life of $7.4$ to $11.8$ hours, but an 8-hour sampling grid is too coarse to detect statistically significant Granger causality.

![Figure 2: Drift–CEX Funding Spread and Lead-Lag Cross-Correlation](../figures/fig2_h1_spread_and_ccf.png)

### 5.2 H2: Cross-Venue Dispersion is Stationary, Moderately Persistent, and Volatility-Sensitive in the Full Sample

Across $N = 979$ 8-hour settlements (`2026-01-25` to `2026-12-17`), absolute Binance–Bybit funding dispersion averages **$4.93\%$ p.a.** (median $3.66\%$ p.a.). Table 4 summarises the persistence and driver regressions.

| Specification | Variable | Estimate | HAC SE | $t$-stat | $p$-value | $R^2$ |
|---|---|---|---|---|---|---|
| ADF Unit Root ($N=979$) | $D_t = \lvert\text{BN} - \text{BB}\rvert$ | $-10.7974$ | — | — | $2.06 \times 10^{-19}$ | — |
| AR(1) Persistence ($N=979$) | $\phi$ ($D_{t-1}$) | $0.2885$ | $0.0707$ | $4.081$ | $4.45 \times 10^{-5}$ | — |
| Full-Sample OLS ($N=979$) | $\beta_{\text{RV}}$ ($\text{RV}_{7d}$) | $0.0407$ | $0.0191$ | $2.127$ | $0.0335$ | $0.0294$ |
| Daily OI Sample ($N=30$ days) | $\beta_{\text{RV}}$ ($\text{RV}_{7d}$) | $0.0511$ | $0.0190$ | $2.688$ | $0.0072$ | $0.1382$ |
| Daily OI Sample ($N=30$ days) | $\beta_{\text{HHI}}$ ($\text{HHI}_t$) | $-0.4845$ | $0.1529$ | $-3.169$ | $0.0015$ | $0.1382$ |
| **Robustness:** $\lvert\text{BN} - \text{OKX}\rvert$ ($N=280$) | $\phi$ (AR(1)) | $0.1647$ | $0.0897$ | $1.836$ | $0.0663$ | — |
| **Robustness:** $\lvert\text{BN} - \text{OKX}\rvert$ ($N=280$) | $\beta_{\text{RV}}$ ($\text{RV}_{7d}$) | $0.0088$ | $0.0181$ | $0.483$ | $0.6290$ | $0.0029$ |
| **Robustness:** 4-Venue Std ($N=89$) | $\beta_{\text{RV}}$ ($\text{RV}_{7d}$) | $0.0045$ | $0.0307$ | $0.146$ | $0.8836$ | $0.0003$ |

**H2 therefore yields mixed results:**
1. **Persistence:** Dispersion is stationary (rejecting a unit root at $p < 10^{-18}$) and exhibits statistically significant positive autocorrelation ($\phi = 0.2885$, $p < 10^{-4}$), though decay is rapid.
2. **Realised volatility:** Over the 11-month Binance–Bybit sample, higher 7-day realised volatility significantly widens dispersion ($\beta_{\text{RV}} = 0.0407$, $p = 0.0335$), explaining $2.94\%$ of variance. However, this relationship disappears in both the 93-day Binance–OKX subsample ($p = 0.6290$) and the 30-day 4-venue panel including Drift ($p = 0.8836$), where idiosyncratic on-chain orderflow dominates.
3. **OI concentration (HHI):** Contrary to our pre-registered expectation that higher OI concentration increases funding dispersion, $\beta_{\text{HHI}}$ is negative ($-0.4845$, $p = 0.0015$) over the 30-day Binance–Bybit OI window. Because HHI spans a narrow range ($0.5112$–$0.5697$) over just 30 days, we do not treat this negative slope as structural evidence without a longer multi-venue OI series.

![Figure 3: CEX Funding Dispersion vs. 7-Day Realised Volatility](../figures/fig3_h2_dispersion_rv.png)

### 5.3 H3: CME SOL Futures Basis Cointegration (Untested)

Yahoo Finance (`SOL=F`) returned only a single observation (`2026-12-17`). Because no public, unauthenticated REST endpoint provides historical CME Solana futures daily settlements, **H3 is untested**. Evaluating whether CME basis and perpetual funding share a single stochastic carry factor requires licensed CME DataMine or institutional futures data.

### 5.4 H4: On-Chain Liquidation Cascades on Drift

Across the 530 liquidation records observed on Drift (`2026-11-25` to `2026-12-16`, spanning 125 unique liquidated user accounts), events break down into `spotBankruptcy` ($251$), `liquidatePerp` ($162$), and `liquidateSpot` ($117$). Conditional on an hour having at least one liquidation ($26$ active hours), hourly counts average $20.38$ (median $3.0$, 95th percentile $88.0$, max $251$). Applying our pre-registered rule ($\ge 10$ liquidations/hour) identifies **6 cascade hours** (Table 5).

| Cascade Hour (UTC) | Liquidations | Dominant Event Type | SOL Oracle ($) | 1h Return | Mark-Oracle Basis (bps) | Annualised Funding |
|---|---|---|---|---|---|---|
| `2026-11-25 03:00` | 251 | `spotBankruptcy` (251) | \$68.92 | $-0.64\%$ | $+22.50\text{ bps}$ | $+74.81\%$ p.a. |
| `2026-12-03 12:00` | 58 | `liquidatePerp` / `Spot` | \$64.79 | $-1.14\%$ | $-15.82\text{ bps}$ | $-28.56\%$ p.a. |
| `2026-12-04 20:00` | 15 | `liquidatePerp` / `Spot` | \$62.92 | $-0.90\%$ | $-14.62\text{ bps}$ | $-24.17\%$ p.a. |
| `2026-12-04 22:00` | 98 | `liquidatePerp` / `Spot` | \$61.52 | $-0.79\%$ | $-19.78\text{ bps}$ | $-43.00\%$ p.a. |
| `2026-12-04 23:00` | 40 | `liquidatePerp` / `Spot` | \$59.93 | $-2.61\%$ | $+14.49\text{ bps}$ | $+45.60\%$ p.a. |
| `2026-12-05 01:00` | 13 | `liquidatePerp` / `Spot` | \$57.21 | $-1.55\%$ | $-15.86\text{ bps}$ | $-28.68\%$ p.a. |

Two microstructure facts emerge from Table 5 and Figure 4:
1. **Tail returns and basis dislocation:** Every cascade hour coincided with a strictly negative 1-hour SOL return (mean $-1.274\%$ vs. $-0.020\%$ across $704$ non-cascade hours; mean $|r_{1h}| = 1.274\%$ vs. $0.369\%$, one-sided Mann-Whitney $U = 3{,}938.0$, $p = 7.59 \times 10^{-6}$). Simultaneously, absolute mark-oracle basis widened more than threefold to $17.18\text{ bps}$ (vs. $5.00\text{ bps}$ in non-cascade hours, Mann-Whitney $U = 4{,}094.0$, $p = 8.65 \times 10^{-8}$), generating extreme hourly funding spikes ($+74.81\%$ and $-43.00\%$ p.a.).
2. **Bankruptcy vs. perp liquidation waves:** The November 25 spike ($251$ events) consisted entirely of `spotBankruptcy` resolutions in a single hour—consistent with socialized-loss/bankruptcy settlement batches—whereas the December 3–5 cluster ($224$ events across 5 cascade hours as SOL fell from \$64.79 to \$57.21) reflects classic multi-hour leveraged liquidation clustering. Because CEX tick-level liquidation timestamps are unavailable via public REST, cross-venue propagation speed (on-chain vs. CEX) remains untested.

![Figure 4: Drift Protocol SOL-PERP Hourly Liquidations and Oracle Price](../figures/fig4_h4_cascades.png)

---

## 6. Economic Significance: Net-of-Fees Breakeven

Statistical significance does not imply tradable alpha. We evaluate whether the observed cross-venue CEX funding dispersion ($4.93\%$ p.a. mean, $3.66\%$ p.a. median) survives transaction costs for a delta-neutral arbitrageur going long one perpetual and short another.

A $4.93\%$ p.a. annualised spread equals **$1.35\text{ bps/day}$** ($0.45\text{ bps}$ per 8-hour settlement). Entering and exiting a two-leg perpetual spread requires four executions. Assuming a conservative institutional taker fee of $2.5\text{ bps}$ per fill ($5\text{ bps}$ per leg, **$10\text{ bps}$ total round-trip cost**, excluding bid-ask spread, slippage, and margin financing cost), an arbitrageur requires:
$$\frac{10.0\text{ bps}}{1.35\text{ bps/day}} = \mathbf{7.4\text{ days}}$$
of uninterrupted $4.93\%$ p.a. spread merely to break even on fees. Yet our AR(1) estimate ($\phi = 0.2885$) implies that $71\%$ of a dispersion shock decays within a single 8-hour settlement and $92\%$ decays within 16 hours. Consequently, **cross-venue CEX funding dispersion is transient noise for taker execution** and is only potentially monetisable by passive maker-rebate market makers or multi-week structural carry positions (such as Drift's $+6.77\%$ p.a. premium over CEXs, where a $10\text{ bps}$ round-trip fee clears in $5.4$ days—provided smart-contract and operational risk are priced separately).

---

## 7. Discussion, Limitations, and Conclusion

### 7.1 Correlation vs. Causation
All lead-lag, ECM, and dispersion regressions in this paper establish statistical association and mean-reversion speed, not causal price-discovery leadership. Establishing whether CEX orderflow causally drives on-chain funding updates would require synchronised sub-second orderbook quotes, Pyth oracle-update timestamps, and Drift keeper-crank transaction slots to exploit exogenous network-congestion or oracle-latency instruments.

### 7.2 Key Limitations
1. **Short on-chain sample ($N = 711$ hours / $89$ aligned 8h settlements):** Sufficient for short-horizon mean-reversion estimation, but insufficient for low-frequency cointegration or regime-switching inference.
2. **Untested cross-venue legs (H3 & H4):** CME historical settlements (`SOL=F`) and CEX tick-level liquidation feeds are gated behind paid institutional APIs; we report H3 as untested and H4 as single-venue on-chain clustering.
3. **Counterparty and operational risk:** As illustrated by historical protocol operational/key-management compromises on Solana, on-chain collateral carries non-zero tail custody risk that must be subtracted from any gross funding premium.

### 7.3 Conclusion
Using a clean, period- and unit-normalised dataset across Binance, Bybit, OKX, and Drift Protocol, we show that Solana's largest on-chain perpetual venue does not drift indefinitely from centralised funding: the Drift–CEX spread mean-reverts rapidly with a $7.4$- to $11.8$-hour half-life around a $+6.77\%$ p.a. premium, while CEX funding dispersion ($4.93\%$ p.a.) is stationary, rises modestly with realised volatility in the full sample, and decays far too rapidly to cover two-leg taker fees.

---

## References

- Ackerer, D., Hugonnier, J., & Jermann, U. (2024). *Perpetual Futures Pricing*. NBER Working Paper No. 32936.
- He, S., Manela, A., Ross, O., & von Wachter, V. (2022). *Fundamentals of Perpetual Futures*. arXiv:2212.06888.
- Lehar, A., & Parlour, C. A. (2022). *Systemic Fragility in Decentralized Markets*. Swiss National Bank Working Paper.

---

## Appendix: Replication Package

All data, unit tests, and Python scripts are publicly archived at `https://github.com/jlam000/solana-perp-funding-econometrics` and execute deterministically via `python run_all.py` (and `pytest`):

1. `scripts/01_fetch_data.py` — Downloads Binance, Bybit, and OKX funding histories and Binance 8h klines into `data/raw/`.
2. `scripts/01c_fetch_drift_and_cme.py` — Downloads Drift `SOL-PERP` funding and liquidations from `data.velocity.exchange` (`limit=750`), Binance/Bybit daily OI, and tests Yahoo Finance `SOL=F`.
3. `scripts/02_build_panel.py` — Normalises 8h vs. 1h funding periods and divides Drift's quote-denominated `fundingRate` by `oraclePriceTwap` to produce `data/processed/tidy_panel.csv`.
4. `scripts/03_econometrics.py` — Runs pre-registered H1–H4 tests with Newey-West HAC standard errors.
5. `scripts/04_robustness.py` — Computes summary statistics, 8h-averaged Drift ECM robustness, and `|Binance - OKX|` dispersion robustness.
6. `scripts/05_full_diagnostics.py` — Runs gap audits, VAR(1) impulse responses, OI/HHI stats, and H4 Mann-Whitney cascade event tests.
7. `scripts/06_make_figures.py` — Generates `figures/fig1_funding_timeseries.png` through `figures/fig4_h4_cascades.png`.
8. `scripts/07_export_paper.py` — Exports `paper/PAPER.docx` and `paper/PAPER.pdf`.
9. `tests/test_normalisation.py` — Automated `pytest` suite verifying period and quote-oracle normalisation invariants.
