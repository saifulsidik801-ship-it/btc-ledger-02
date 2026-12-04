# STRATEGY.md — Patient Breakout Rider with Rally-Gated Burst Re-entry

## What the bot does

The bot trades ETH, SOL and RAY quoted in BTC on 15-minute candles (288
steps, 1 BTC of paper money, 0.3% fee per trade, fills at the next candle's
open). It is deliberately patient: most of a 3-day window is chop, and
churning there only pays fees. It waits in BTC, enters on a breakout, and
re-enters on strong candles only once the rally is confirmed.

## Entry — two rules, in order

1. **Breakout** (always available): the close breaks above the prior
   96-step range high by 0.8%, on a green candle (close above open),
   while the close is above the **96-step SMA** and that SMA is **rising**
   (compared with 24 steps ago). The trend gate is skipped until 96 closes
   of history exist.
2. **Burst re-entry** (only after a breakout buy has fired): a candle
   closes at least 1.0% above its open while above the **24-step SMA**.
   This lets the bot ride the next leg of a confirmed rally. Bursts are
   never used before a breakout: in pure chop they fire on noise and bleed
   fees (measured: ungated bursts score 0.98bn and lose on the bear window).

Buy **100% of total holdings** on either entry. No new entries in the last
6 steps; a 4-step cooldown follows every exit; at most 3 concurrent
positions (in practice one, because a 100% buy takes all the cash).

## Exits — whichever comes first

* **Trailing stop:** close falls 2% below the highest close since entry.
* **SMA break:** close falls below the 96-step SMA.
* **Take-profit:** close rises 7.5% above the fill price.

## Why this shape (practice window Dec 1–4, 2026)

Measured on an exact integer replica of the kit's ledger (verified line by
line against `ledger.ts` in the kit's harness sources):

* The practice window was flat (±1%) for ~216 steps, then ripped about
  +9% in the last ~48 steps — and the rip was mostly **BTC falling 11.3%
  in USD** while the alts fell only 2.5–5.0%, so the alts rose ~9% when
  quoted in BTC. Any long-alt strategy here is really a short-BTC trade.
* Momentum rotation, contrarian dip-buying, Bollinger range-trading,
  cross-sectional reversion, close-location signals and portfolio
  rebalancing were all swept (plus 3,000 random configs over the full
  parameter space): every family caps at **1.05–1.08bn**. The short-term
  legs the oracle rides are barely predictable (momentum persistence
  P(next 4-step return > 0) ≈ 0.54; lag-1 autocorrelation −0.13/−0.16).
* This bot scores **1.0621bn** (final 1.0786 BTC, worst drawdown 1.53%,
  3 trades): the plain breakout rider scores 1.0574bn, and the rally-gated
  burst re-entry adds one trade and +0.5% without hurting robustness.

## Robustness (same replica)

* 4 non-overlapping 72-step sub-windows: 1.000 / 1.000 / 1.000 / 1.062bn
  (the first three are flat chop — the bot correctly does nothing there).
* 6 perturbed twins (each step's log-return scaled by 1 + N(0, 0.25) per
  asset): mean 1.028bn, min 1.006bn — it never scores below 1.005bn.
* Inverted (bear) window: 1.000bn, 0 trades — the bot loses nothing when
  the market falls instead of rallying (no dip-buying, no ungated entries).

## Oracle bound and the honest gap

A perfect-foresight all-in rotation (with the ledger's cash-lag rule
enforced: a sell's proceeds cannot fund a buy decided in the same step)
scores **1.429bn** on the practice window. The live board's top 1 is
**1.2769bn** (final 1.2815 BTC, drawdown 0.35%, 118 trades) — 89% of the
oracle. This entry scores 1.0621bn, about **17% behind top 1 on the same
data**, so it **does not chase the top prize on the practice window**.
Closing that gap would need near-oracle timing of +1% legs whose direction
is a coin flip out of sample, plus riding a one-way BTC crash that may not
repeat in the final window (Dec 11–14, unseen future data). The entry
submitted here is the best *robust* variant found: it never loses money on
any robustness test, and it keeps its powder dry for a real rally instead
of fitting the practice rip harder.
