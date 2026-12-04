# btc-ledger-02

[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/saifulsidik801-ship-it/btc-ledger-02/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/saifulsidik801-ship-it/btc-ledger-02/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

A patient breakout rider for make.fun's "BTC Ledger: Trade 14 Assets, Keep the Most BTC" bounty, $50 in USDC. It trades ETH, SOL and RAY against BTC on 15-minute candles: flat through the chop, 100% in on a confirmed range breakout (close above the prior 96-step high by 0.8%, above a rising 96-step SMA), out on a 2% trailing stop, an SMA break, or a +7.5% take-profit. Once a breakout has confirmed the rally, strong candles (+1.0% or more, above the 24-step SMA) may re-enter. See STRATEGY.md for the full write-up, the measurements, and the honest gap to the board's top entries.

Grade-local on the practice window: 1,062,100,000,000 pBTC (final 1.0786 BTC, worst drawdown 1.53%, 3 trades). Robustness: sub-windows 1.000 / 1.000 / 1.000 / 1.062bn, perturbed twins mean 1.028bn (min 1.006bn), inverted bear window 1.000bn with 0 trades.

## Run it

```sh
python3 main.py
```

The bot reads one candle JSON object per line on stdin and writes one decision (`{"action": "hold"}`, `{"action": "buy", "pct": 100}`, or `{"action": "sell", "pct": 100}`) per line on stdout. Python 3.13, standard library only, no network, no randomness.
