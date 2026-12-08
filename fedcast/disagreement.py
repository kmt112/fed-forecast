"""Where the forecast differs from the market.

Display only. It is computed from a recorded forecast and never written into the ledger, so the number, the spec
hash and the replay are untouched. The question it answers: on which outcomes does FedCast put a materially
different probability from the price, and is that a different expected move or only a wider spread around the
same move?

"FedCast" here is the final track (the machine forecast after any active human views). The reference is the
futures-implied distribution; the prediction market is shown beside it when the entry has one.
"""

from __future__ import annotations

from fedcast import OUTCOMES_BP

# A gap of at least this many points of probability on any outcome is flagged. A display threshold, not a model
# parameter: changing it changes what is highlighted, never a forecast.
FLAG_PP = 5.0
# The two expected changes differ "in direction" when they are at least this far apart; below it the disagreement
# is about the spread around the same expected move.
DIRECTION_BP = 5.0


def _p(probs: dict, outcome: int) -> float:
    return float(probs.get(str(outcome), probs.get(outcome, 0.0)))


def _expected_bp(probs: dict) -> float:
    return sum(o * _p(probs, o) for o in OUTCOMES_BP)


def _against(ours: dict, market: dict) -> dict:
    rows = [{"outcome": o, "fedcast": _p(ours, o), "market": _p(market, o),
             "gap_pp": round(100 * (_p(ours, o) - _p(market, o)), 1)} for o in OUTCOMES_BP]
    for r in rows:
        r["flag"] = abs(r["gap_pp"]) >= FLAG_PP
    largest = max(rows, key=lambda r: abs(r["gap_pp"]))
    exp_ours, exp_mkt = _expected_bp(ours), _expected_bp(market)
    flagged = any(r["flag"] for r in rows)
    kind = "none" if not flagged else "direction" if abs(exp_ours - exp_mkt) >= DIRECTION_BP else "spread"
    return {"rows": rows, "largest": largest, "flag": flagged, "kind": kind,
            "expected_bp": {"fedcast": round(exp_ours, 1), "market": round(exp_mkt, 1)}}


def compute(forecast: dict) -> dict | None:
    """Gaps between the final track and each market read present in the entry; None when there is no futures read."""
    models = forecast.get("models") or {}
    futures = models.get("market_implied")
    if not futures or "probabilities" not in futures:
        return None
    ours = forecast["human_adjusted"]
    out = {"threshold_pp": FLAG_PP, "direction_bp": DIRECTION_BP, "futures": _against(ours, futures["probabilities"])}
    pm = models.get("prediction_market")
    out["prediction_market"] = _against(ours, pm["probabilities"]) if pm and "probabilities" in pm else None
    return out


def _label(outcome: int) -> str:
    return "no change" if outcome == 0 else f"{outcome:+d} bp"


def sentence(d: dict | None) -> str:
    """One plain line for the command line and the page."""
    if d is None:
        return "No futures read in this entry: nothing to compare against."
    f = d["futures"]
    if not f["flag"]:
        return f"FedCast is within {d['threshold_pp']:.0f} points of the futures on every outcome."
    gaps = ", ".join(f"{_label(r['outcome'])} {r['gap_pp']:+.1f}" for r in sorted(f["rows"], key=lambda r: -abs(r["gap_pp"])) if r["flag"])
    e = f["expected_bp"]
    tail = (f"a different expected move (FedCast {e['fedcast']:+.1f} bp, futures {e['market']:+.1f} bp)" if f["kind"] == "direction"
            else f"the same expected move (FedCast {e['fedcast']:+.1f} bp, futures {e['market']:+.1f} bp) with a wider spread")
    return f"FedCast differs from the futures by {d['threshold_pp']:.0f} points or more on: {gaps}. That is {tail}."
