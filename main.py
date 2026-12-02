"""Volatility-timed mean reversion for make.fun btc-race-24h-20261202-1800.

Idea: the average 1-minute move on the dev window (3.6 bps) is far below the
~12 bps round-trip cost, so most hours cannot pay for a trade.  Only the
hours of day whose mean absolute 1-minute move is largest are traded at all;
inside those hours the bot buys dips below the 30-bar average close (or an
oversold RSI, in the RSI variant) and exits on take-profit, trailing stop or
a hold limit.  Outside the active hours it opens nothing.

Hours below were ranked on the frozen dev window (1 Dec 18:00 UTC - 2 Dec
18:00 UTC), mean |1-min move| in bps: 14 UTC 7.18, 15 UTC 5.67, 08 UTC 5.36,
16 UTC 5.33, 02 UTC 4.73, 03 UTC 4.67, 22 UTC 4.49, 00 UTC 4.25; the quiet
hours (10 UTC 1.75, 11 UTC 2.06) are left out entirely.

Python 3.13, standard library only.  Deterministic: integer math only, no
clock, no environment, no randomness.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"

# ---- tuned constants (FINAL: top-6 hours, dip 15, TP 60, trail 80, hold 90)
ACTIVE_HOURS = (2, 3, 8, 14, 15, 16)
ENTRY_MODE = "dip"  # "dip" or "rsi"
DIP_BPS = 15
RSI_LEN = 14
RSI_MAX = 30
SMA_LEN = 30
NOTIONAL = 250_000_000  # $250 in USDC quote units (6 decimals)
TP_BPS = 60
TRAIL_BPS = 80
HOLD_BARS = 90
LOSS_STOP = 25_000_000  # $25 realised-loss stop, in quote units
DEPTH_FLOOR = 400_000_000_000  # $400k pool depth, in USDC raw units
MAX_SLIPPAGE_BPS = 200


def rsi(closes, length):
    """Simple-average RSI over the last `length` price changes; None if too short."""
    if len(closes) < length + 1:
        return None
    gains = 0
    losses = 0
    for i in range(len(closes) - length, len(closes)):
        d = closes[i] - closes[i - 1]
        if d > 0:
            gains += d
        else:
            losses -= d
    if losses == 0:
        return 100.0 if gains > 0 else 50.0
    if gains == 0:
        return 0.0
    rs = gains / losses
    return 100.0 - 100.0 / (1.0 + rs)


class Bot:
    def __init__(self):
        self.closes = []          # closes, oldest first
        self.entry_price = None   # price-scale-5 close value at entry
        self.peak = None          # highest close since entry
        self.held = 0             # bars the current position has been held
        self.realised = 0         # realised PnL in quote units (closed trades)
        self.pending = None       # (cost, cash_before) of a sell awaiting fill

    def on_batch(self, state, batch):
        bar = state.latest.get(SYMBOL)
        if bar is None:
            return []
        close = int(bar["c"])
        hour = (int(bar["t"]) // 3_600_000) % 24
        self.closes.append(close)
        if len(self.closes) > 96:
            self.closes = self.closes[-96:]

        # Settle a pending sell: once the position is gone, the cash change
        # since the sell was decided is its net proceeds.
        if self.pending is not None and SYMBOL not in state.positions:
            cost, cash_before = self.pending
            self.realised += state.cash - cash_before - cost
            self.pending = None

        pos = state.positions.get(SYMBOL)
        if pos is not None:
            return self._manage(state, pos, close)
        return self._maybe_enter(state, close, hour)

    def _manage(self, state, pos, close):
        if self.entry_price is None:
            # First batch holding the position: derive the entry price from
            # the cost basis (quote units) and quantity (qty_scale 8).
            # value = qty * price // 10**7, so price = cost * 10**7 // qty.
            self.entry_price = pos.cost * 10**7 // pos.qty if pos.qty else close
            self.peak = close
            self.held = 0
        else:
            if close > self.peak:
                self.peak = close
            self.held += 1
        sell = False
        if close * 10_000 >= self.entry_price * (10_000 + TP_BPS):
            sell = True  # take-profit
        elif close * 10_000 <= self.peak * (10_000 - TRAIL_BPS):
            sell = True  # trailing stop
        elif self.held >= HOLD_BARS:
            sell = True  # hold limit
        if not sell:
            return []
        self.pending = (pos.cost, state.cash)
        self.entry_price = None
        self.peak = None
        self.held = 0
        return [{
            "side": "sell",
            "symbol": SYMBOL,
            "qty": pos.qty,
            "max_slippage_bps": MAX_SLIPPAGE_BPS,
        }]

    def _maybe_enter(self, state, close, hour):
        if state.warming_up:
            return []
        if self.realised <= -LOSS_STOP:
            return []
        if hour not in ACTIVE_HOURS:
            return []
        if len(self.closes) < SMA_LEN + 1:
            return []
        depth = state.depth_at(SYMBOL)
        if depth is None or depth[0] < DEPTH_FLOOR:
            return []
        if state.cash < NOTIONAL:
            return []
        if ENTRY_MODE == "dip":
            sma = sum(self.closes[-SMA_LEN:]) // SMA_LEN
            if close * 10_000 > sma * (10_000 - DIP_BPS):
                return []
        else:  # rsi
            value = rsi(self.closes, RSI_LEN)
            if value is None or value >= RSI_MAX:
                return []
        return [{
            "side": "buy",
            "symbol": SYMBOL,
            "notional_quote_units": NOTIONAL,
            "max_slippage_bps": MAX_SLIPPAGE_BPS,
        }]


def on_batch(state, batch):
    return BOT.on_batch(state, batch)


BOT = Bot()
makefun_bars.run(on_batch)
