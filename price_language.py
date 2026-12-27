"""Normalize explicit Uzbek upper-price phrases before the existing amount parser.

Only quantified currency/scale expressions followed by a supported ceiling phrase
are changed. Other numbers, negation, and hardware units are left untouched.
"""
import re

_VALUE = r"(?:\d{1,3}(?:[ .,\u00a0\u202f]\d{3})+|\d+)(?:[.,]\d{1,2})?"
_USD = r"(?:\$|usd|dol{1,2}ar(?:s|i)?|доллар(?:ов|а)?)"
_CURRENCY = rf"(?:{_USD}|so['‘’ʻʼ\x60]?m|uzs|с[ўу]м)"
_SCALE = r"(?:ming|минг|тыс(?:яч)?|mln|million|миллион(?:ов|а)?|млн|k)"
_APOS = r"['‘’ʻʼ\x60]"
_UPPER = rf"(?:(?:dan|дан)\s*(?:oshmasin|ошмасин|(?:qimmat|ko{_APOS}?p|ortiq)\s+bo{_APOS}?lmasin|(?:қиммат|кўп|ортиқ)\s+бўлмасин))"
_CEIL = re.compile(
    rf"(?<![\w.,])(?P<amount>(?:{_USD}\s*{_VALUE}(?:\s*{_SCALE})?|{_VALUE}\s*(?:{_SCALE}(?:\s*{_CURRENCY})?|{_CURRENCY})))\s*{_UPPER}(?!\w)",
    re.IGNORECASE,
)


def normalize_budget_ceilings(text):
    """Use the existing parser's gacha token; no change to budget arithmetic."""
    return _CEIL.sub(lambda m: m["amount"] + " gacha", text)
