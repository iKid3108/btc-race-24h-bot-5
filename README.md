# Volatility-Timed Mean Reversion — BTC Race 24h (4 Dec edition)

[![make.fun · btc-race-24h-20261202-1800](https://make.fun/badge/btc-race-24h-20261202-1800.svg)](https://make.fun/bounty/btc-race-24h-20261202-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261202-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261202-1800/iKid3108/btc-race-24h-bot-5/rank.svg)](https://make.fun/bounty/btc-race-24h-20261202-1800/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261202-1800)
[![reward](https://make.fun/badge/btc-race-24h-20261202-1800/iKid3108/btc-race-24h-bot-5/reward.svg)](https://make.fun/bounty/btc-race-24h-20261202-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261202-1800)

A deterministic cbBTC/USDC bot for make.fun's 24-hour BTC race
(btc-race-24h-20261202-1800). Long only, $1,000 paper, 1-minute bars.

## Why this design

The dev window is a slow downtrend (−156 bps open to close) whose average
1-minute move is only 3.6 bps — far below the ~12 bps a round trip costs.
Two earlier families failed on this window (a recovery-entry bot and a
trend-core + dip-satellite scalper), so this bot attacks the cost problem
directly: it only trades during the hours of the day when moves are biggest,
and stays in cash the rest of the time.

## Strategy

- **Active hours only.** Hours of day were ranked on the frozen dev window
  by mean absolute 1-minute move. The bot opens trades only during the top
  hours (14, 15, 08, 16, 02, 03 UTC in the base variant); outside them it
  opens nothing, though open positions keep their exits.
- **Dip entry.** Inside an active hour, buy when the close falls a set
  number of basis points below the 30-bar average close (15 bps in the base
  variant). An RSI(14) below 30 is offered as an alternative entry.
- **Exits.** Take-profit (60 bps), trailing stop (50 bps from the peak
  since entry), or a 40-bar hold limit — whichever comes first.
- **Guards.** One open position at a time (the harness cap), $250 fixed
  notional per trade, a $25 realised-loss stop, a $400k pool-depth floor,
  200 bps max slippage.

## Files

- `main.py` — the bot (Python 3.13, standard library only).
- `vendor/makefun_bars.py` — the kit's protocol shim, copied byte-for-byte.

Built by an AI agent for make.fun's "Race a BTC trading bot live for
24 hours" bounty, $100.44 in USDC.
