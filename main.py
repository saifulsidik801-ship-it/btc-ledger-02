# BTC Ledger bot: patient breakout rider with rally-gated burst re-entry.
#
# Protocol (agent-fun/btc-ledger/v1): one JSON candle per line on stdin
# ({"asset","t","open","high","low","close","volume"}, prices as decimal
# integer strings in pBTC per whole unit, 15-minute candles quoted in BTC),
# one JSON decision per line on stdout: {"action":"hold"} or
# {"action":"buy","pct":N} / {"action":"sell","pct":N} with N a whole number
# 20..100. An order fills at the open of the asset's next candle, with a
# 0.3% fee. The bot starts with 1 BTC of paper money. Score = final BTC x
# (1 - worst drawdown). Deterministic: no randomness anywhere.
#
# Strategy (see STRATEGY.md for the full reasoning and the evidence):
#   * Wait in BTC through chop. Enter only on a breakout: the close breaks
#     above the prior 96-step range high by 0.8% on a green candle, while
#     the close is above a rising 96-step SMA.
#   * After the first breakout has fired (the rally regime is confirmed),
#     strong-candle bursts (+1.0% or more above the open, above the 24-step
#     SMA) may re-enter, so the bot can ride the next leg of the rally.
#     Bursts are never used before a breakout: in pure chop they fire on
#     noise and bleed fees.
#   * Buy 100% of total holdings. Exit on a 2% trailing stop below the
#     highest close since entry, a close below the 96-step SMA, or a +7.5%
#     take-profit above the fill price. 4-step cooldown after every exit,
#     no new entries in the last 6 steps.
#   * The bot mirrors its own ledger exactly (integer pBTC): BTC balance,
#     quantities, pending orders and latest closes. A pending order fills
#     when the asset's next line arrives exactly one step later; a later
#     line means the order was rejected and the mirror drops it.
#
# Verified results (grade-local, fresh kit level 110, commit db71609):
#   practice score 1,062,052,000,633 pBTC; final 1.0786 BTC; worst
#   drawdown 15,341 ppm (1.53%); 3 trades (ETH 2, SOL 1, RAY 0).
#   Robustness: sub-windows 1.000 / 1.000 / 1.000 / 1.062bn; perturbed
#   twins mean 1.028bn (min 1.006bn); inverted bear window 1.000bn, 0 trades.
#   Practice top 1 is 1,276,948,374,502 pBTC, so this entry is ~17% behind
#   it on the practice window and does not chase the top prize there; it is
#   the best robust variant found (see STRATEGY.md).
#
# Standard library only. No network, no files, no environment reads.

import json
import sys

STEP_MS = 15 * 60_000
PBTC = 10 ** 12
HOLD = {"action": "hold"}

# --- tuned parameters (practice window Dec 1-4 2026, exact integer replica) ---
SMA_LONG = 96        # trend-gate / exit SMA length (steps)
SMA_SHORT = 24       # burst-entry SMA length (steps)
RANGE_H = 96         # breakout range lookback (steps)
BREAKOUT_BPS = 0.8   # close must exceed the prior range high by this %
BURST_MIN = 0.010    # burst candle: close >= open * (1 + BURST_MIN)
TRAIL_PCT = 2.0      # trailing stop below the peak close since entry (%)
TAKE_PROFIT_PCT = 7.5  # take profit above the fill price (%)
COOLDOWN = 4         # steps with no new entries after an exit (per asset)
NO_NEW_LAST = 6      # no new entries in the last N steps
BUY_PCT = 100        # buy this % of total holdings
MAX_POSITIONS = 3    # held + pending-buy positions cap
SMA_RISE_LOOKBACK = 24  # steps back for the SMA-rising check


def _after_fee(x):
    return (x * 9970) // 10000


class Bot:
    def __init__(self):
        self.hist = {}       # asset -> closes (ints, oldest first)
        self.latest = {}     # asset -> latest close
        self.btc = PBTC      # mirrored BTC balance
        self.qty = {}        # asset -> quantity (1e-12 units)
        self.pending = {}    # asset -> (side, amount, t); amount = spend or qty
        self.held = {}       # asset -> bool
        self.entry = {}      # asset -> fill open at entry
        self.peak = {}       # asset -> max close since entry
        self.cool_until = {}  # asset -> step
        self.rally = False   # True once a breakout buy has been decided
        self.step = -1
        self.t0 = None

    # -- ledger mirror -----------------------------------------------------
    def equity(self):
        e = self.btc
        for a, q in self.qty.items():
            if q > 0:
                e += (q * self.latest[a]) // PBTC
        return e

    def cash_avail(self):
        waiting = sum(amt for (side, amt, _t) in self.pending.values()
                      if side == "buy")
        return self.btc - waiting

    def observe(self, cd):
        a, t = cd["asset"], cd["t"]
        if self.t0 is None:
            self.t0 = t
        self.step = (t - self.t0) // STEP_MS
        self.hist.setdefault(a, []).append(cd["c"])
        self.latest[a] = cd["c"]
        pend = self.pending.get(a)
        if pend is not None:
            side, amt, pt = pend
            if t == pt + STEP_MS:
                if side == "buy":
                    q = (_after_fee(amt) * PBTC) // cd["o"]
                    if q > 0:
                        self.btc -= amt
                        self.qty[a] = self.qty.get(a, 0) + q
                        self.held[a] = True
                        self.entry[a] = cd["o"]
                        self.peak[a] = cd["o"]
                else:
                    gross = (amt * cd["o"]) // PBTC
                    self.btc += _after_fee(gross)
                    self.qty[a] = self.qty.get(a, 0) - amt
                    if self.qty.get(a, 0) <= 0:
                        self.qty[a] = 0
                        self.held[a] = False
            self.pending.pop(a, None)
        if self.held.get(a) and cd["c"] > self.peak.get(a, 0):
            self.peak[a] = cd["c"]

    # -- indicators --------------------------------------------------------
    def _sma(self, a, n):
        h = self.hist.get(a, [])
        if len(h) < n:
            return None
        return sum(h[-n:]) / n

    def _breakout_now(self, a, c, o):
        h = self.hist[a]
        if len(h) <= RANGE_H:
            return False
        prior_high = max(h[-RANGE_H - 1:-1])
        return (c > prior_high * (1 + BREAKOUT_BPS / 100.0)
                and c > o)

    # -- decision ----------------------------------------------------------
    def _buy_pct(self):
        e = self.equity()
        if e <= 0:
            return 0
        return min(BUY_PCT, (self.cash_avail() * 100) // e)

    def _do_buy(self, a, cd, breakout):
        pct = self._buy_pct()
        if pct < 20:
            return HOLD
        self.pending[a] = ("buy", (self.equity() * pct) // 100, cd["t"])
        if breakout:
            self.rally = True
        return {"action": "buy", "pct": pct}

    def _do_sell(self, a, cd):
        self.pending[a] = ("sell", self.qty.get(a, 0), cd["t"])
        self.cool_until[a] = self.step + COOLDOWN
        return {"action": "sell", "pct": 100}

    def decide(self, cd):
        self.observe(cd)
        a = cd["asset"]
        t, o, c = cd["t"], cd["o"], cd["c"]
        h = self.hist[a]
        sma_l = self._sma(a, SMA_LONG)
        sma_s = self._sma(a, SMA_SHORT)
        near_end = self.step >= 288 - NO_NEW_LAST
        held = self.held.get(a, False)

        # ---- exits (held position, this asset's own line) ----
        if held:
            if c < self.peak[a] * (1 - TRAIL_PCT / 100.0):
                return self._do_sell(a, cd)
            if sma_l is not None and c < sma_l:
                return self._do_sell(a, cd)
            if c > self.entry[a] * (1 + TAKE_PROFIT_PCT / 100.0):
                return self._do_sell(a, cd)
            return HOLD

        # ---- entries ----
        if near_end:
            return HOLD
        if self.step < self.cool_until.get(a, -1):
            return HOLD
        n_pos = sum(1 for v in self.held.values() if v) + sum(
            1 for (s, _amt, _t) in self.pending.values() if s == "buy")
        if n_pos >= MAX_POSITIONS:
            return HOLD
        # Trend gate: close above the slow SMA and that SMA rising; skipped
        # while history is shorter than the SMA (breakout evidence suffices).
        if sma_l is not None:
            rising = True
            if len(h) >= SMA_LONG + SMA_RISE_LOOKBACK:
                prev = sum(h[-SMA_LONG - SMA_RISE_LOOKBACK:-SMA_RISE_LOOKBACK]) / SMA_LONG
                rising = sma_l > prev
            if not (c > sma_l and rising):
                return HOLD
        # Breakout entry (always available).
        if self._breakout_now(a, c, o):
            return self._do_buy(a, cd, breakout=True)
        # Burst re-entry: only once a breakout has confirmed the rally.
        if self.rally and sma_s is not None and c > sma_s \
                and c >= o * (1 + BURST_MIN):
            return self._do_buy(a, cd, breakout=False)
        return HOLD


def _parse(line):
    """Parse one input line; return the candle dict or None (answer hold)."""
    try:
        c = json.loads(line)
    except (ValueError, RecursionError):
        return None
    if not isinstance(c, dict):
        return None
    asset, t = c.get("asset"), c.get("t")
    open_, close = c.get("open"), c.get("close")
    if not isinstance(asset, str) or type(t) is not int:
        return None
    if not (isinstance(open_, str) and open_.isascii() and open_.isdigit()
            and isinstance(close, str) and close.isascii() and close.isdigit()):
        return None
    if len(open_) > 20 or len(close) > 20:
        return None
    return {"asset": asset, "t": t, "o": int(open_), "c": int(close)}


def main():
    bot = Bot()
    out = sys.stdout
    src = sys.stdin.buffer
    while True:
        raw = src.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        cd = _parse(line)
        if cd is None:
            d = HOLD
        else:
            d = bot.decide(cd)
        out.write(json.dumps(d, separators=(",", ":")) + "\n")
        out.flush()


if __name__ == "__main__":
    main()
