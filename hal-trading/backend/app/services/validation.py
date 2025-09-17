# backend/app/services/validation.py
from __future__ import annotations
from typing import Tuple, Optional


def validate_tick(value: Optional[float], tick: float) -> Tuple[bool, str]:
    """
    Ensure value aligns to the tick size: (value / tick) is an integer within small tolerance.
    Returns (ok, message).
    """
    if value is None:
        return True, "ok"
    try:
        v = float(value)
        t = float(tick)
        steps = round(v / t)
        aligned = round(steps * t, 10)
        if abs(aligned - v) <= 1e-6:
            return True, "ok"
        return False, f"Invalid price {v:.4f}: must align to tick size {t:.2f}."
    except Exception:
        return False, "Invalid numeric price."


def non_negative_quantity(qty: Optional[int]) -> Tuple[bool, str]:
    if qty is None:
        return False, "Quantity is required."
    try:
        q = int(qty)
        if q <= 0:
            return False, "Quantity must be positive."
        return True, "ok"
    except Exception:
        return False, "Quantity must be an integer."


def deviation_ok(limit_price: Optional[float], ltp: Optional[float], max_pct: float) -> Tuple[bool, str, float]:
    """
    Validate limit deviation vs latest price.
    Returns (ok, msg, deviation_pct)
    """
    if limit_price is None or ltp is None:
        return True, "ok", 0.0
    try:
        dev = abs(float(limit_price) - float(ltp)) / float(ltp) * 100.0
        if dev <= float(max_pct):
            return True, "ok", dev
        return False, f"Limit deviates {dev:.1f}% from market (> {max_pct:.1f}%).", dev
    except Exception:
        return False, "Failed to compute deviation.", 0.0
