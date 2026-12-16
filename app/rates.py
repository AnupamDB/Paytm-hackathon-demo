"""Mid-market rates from the European Central Bank (via Frankfurter), with a saved fallback."""
import time
from decimal import Decimal as D

import httpx

from .parsing import CURRENCIES

URL = "https://api.frankfurter.dev/v1/latest"
SAVED = {'date': '2026-12-15', 'rates': {'AUD': '1.6661', 'CAD': '1.549', 'CHF': '0.9321', 'GBP': '0.83685', 'INR': '98.7385', 'JPY': '173.92', 'NZD': '2.0054', 'SEK': '11.3465', 'SGD': '1.3963', 'USD': '1.0733'}}
_cache = {"at": 0.0, "data": None}


def get_rates() -> dict:
    """{'inr': {'USD': Decimal, ...}, 'date': str, 'live': bool}"""
    if _cache["data"] and time.time() - _cache["at"] < 3600:
        return _cache["data"]
    try:
        r = httpx.get(URL, params={"base": "EUR", "symbols": ",".join(["INR", *(c for c in CURRENCIES if c != "EUR")])},
                      timeout=6, follow_redirects=True)
        r.raise_for_status()
        body, live = r.json(), True
        per_eur = {k: D(str(v)) for k, v in body["rates"].items()}
        data = _to_inr(per_eur, body["date"], live)
    except (httpx.HTTPError, ValueError, KeyError, ArithmeticError):
        data = _to_inr({k: D(v) for k, v in SAVED["rates"].items()}, SAVED["date"], False)
        _cache.update(at=time.time() - 3540, data=data)  # retry in a minute
        return data
    _cache.update(at=time.time(), data=data)
    return data


def _to_inr(per_eur: dict, day: str, live: bool) -> dict:
    per_eur = {**per_eur, "EUR": D(1)}
    return {"inr": {c: (per_eur["INR"] / per_eur[c]).quantize(D("0.0001")) for c in CURRENCIES},
            "date": day, "live": live}
