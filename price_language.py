"""Normalize explicit Uzbek upper-price phrases before the existing amount parser.

Only explicit quantified money/ceiling expressions and supported upper limit
phrases are changed. Other numbers, negation, and hardware units stay untouched.
"""
import re

_VALUE = r"(?:\d{1,3}(?:[ .,\u00a0\u202f]\d{3})+|\d+)(?:[.,]\d{1,2})?"
_USD = r"(?:\$|usd|dol{1,2}ar(?:s|i)?|доллар(?:ов|а)?)"
_CURRENCY = rf"(?:{_USD}|so['‘’ʻʼ\x60]?m|uzs|с[ўу]м)"
_SCALE = r"(?:ming|минг|тыс(?:яч)?|mln|million|миллион(?:ов|а)?|млн|k)"
_APOS = r"['‘’ʻʼ\x60]"
_O = rf"(?:o{_APOS}?|ö|o\u0308)"
_SH = r"(?:sh|ş|s\u0327)"
_GACHA = r"ga(?:ç|c\u0327)a"
_UPPER = rf"(?:(?:dan|дан)\s*(?:o{_SH}masin|ошмасин|(?:qimmat|k{_O}p|ortiq)\s+b{_O}lmasin|(?:қиммат|кўп|ортиқ)\s+бўлмасин))"
# Recognize the revised currency only in an explicit quantified expression.
# A specific word mapping, not Unicode-wide accent stripping; keep surrounding
# product spelling unchanged for display and the separate retrieval normalizer.
_REVISED_CURRENCY = re.compile(
    rf"(?<![\w.,])(?P<number>{_VALUE}\s*(?:{_SCALE}\s*)?)s(?:ö|o\u0308)m(?=(?:gacha|{_GACHA}|{_UPPER})(?!\w)|(?!\w))",
    re.IGNORECASE,
)
_REVISED_END = re.compile(
    rf"(?<![\w.,])(?P<amount>(?:{_USD}\s*{_VALUE}(?:\s*{_SCALE})?|{_VALUE}(?:\s*{_SCALE})?(?:\s*{_CURRENCY})?))\s*{_GACHA}(?!\w)",
    re.IGNORECASE,
)
_CEIL = re.compile(
    rf"(?<![\w.,])(?P<amount>(?:{_USD}\s*{_VALUE}(?:\s*{_SCALE})?|{_VALUE}\s*(?:{_SCALE}(?:\s*{_CURRENCY})?|{_CURRENCY})))\s*{_UPPER}(?!\w)",
    re.IGNORECASE,
)


def normalize_budget_ceilings(text):
    """Use the existing parser's money/gacha tokens; no arithmetic change."""
    text = _REVISED_CURRENCY.sub(lambda m: m["number"] + "so‘m", text)
    text = _REVISED_END.sub(lambda m: m["amount"] + " gacha", text)
    return _CEIL.sub(lambda m: m["amount"] + " gacha", text)


# Deliberately fail closed for explicit lower/range wording. Do not reinterpret
# it as a ceiling, and do not claim that arbitrary ranges are implemented.
# Called AFTER the existing ceiling normalizer: "dan qimmat bo'lmasin" remains
# a valid upper cap. Require quantified money, not storage or a model number.
_AMOUNT = rf"(?:{_USD}\s*{_VALUE}(?:\s*{_SCALE})?|{_VALUE}\s*(?:{_SCALE}(?:\s*(?:{_CURRENCY}|s(?:ö|o\u0308)m))?|{_CURRENCY}|s(?:ö|o\u0308)m))"
_LOWER = rf"(?:qimmat(?:roq)?|қиммат(?:роқ)?|yuqori(?:roq)?|юқори(?:роқ)?|ortiq|ортиқ|k{_O}p|кўп|arzon\s+emas|арзон\s+эмас|boshlab|бошлаб)"
_LOWER_NEGATION = rf"(?!\s+(?:emas|эмас|b{_O}lmasin|бўлмасин))(?!\w)"
_UNSUPPORTED = re.compile(
    rf"(?<![\w.,])(?:(?:от|kamida|камида|не\s+менее|at\s+least)\s+{_AMOUNT}(?!\w)|"
    rf"от\s+{_VALUE}\s+до\s+{_AMOUNT}(?!\w)|"
    rf"(?<!не )(?<!not )(?:дороже|больше|свыше|over)\s+{_AMOUNT}(?!\w)|"
    rf"{_AMOUNT}\s*(?:dan|дан)\s*{_LOWER}{_LOWER_NEGATION}|"
    rf"(?:{_AMOUNT}|{_VALUE})\s*(?:dan|дан)\s*{_AMOUNT}\s*(?:gacha|гача|{_GACHA})(?!\w)|"
    rf"{_VALUE}\s*[-–—]\s*{_AMOUNT}(?!\w))",
    re.IGNORECASE,
)
UNSUPPORTED_PRICE_BOUNDS = "Minimal narx yoki narx oralig‘i hozircha qo‘llanmaydi. Faqat yuqori narx chegarasini (gacha) yozing."


# A monthly amount is not a full listed price; require adjacent money wording.
_MONTH = r"(?:oyiga|ойига|в\s+месяц)"
_MONTH_AMOUNT = rf"(?:{_AMOUNT})(?:\s*(?:gacha|гача|{_GACHA}))?"
_MONTHLY = re.compile(
    rf"(?<![\w.,])(?:{_MONTH}\s+(?:(?:до|max|under|up\s+to)\s+)?{_MONTH_AMOUNT}(?!\w)|"
    rf"{_MONTH_AMOUNT}\s*(?:/\s*(?:oy|ой|мес\.?)|{_MONTH})(?!\w))",
    re.IGNORECASE,
)
UNSUPPORTED_MONTHLY_PAYMENT = "Oylik muddatli to‘lov bo‘yicha qidiruv hozircha qo‘llanmaydi. Jami narx chegarasini yozing."


def require_supported_price_bounds(normalized_text):
    text = " ".join(normalized_text.split())
    if _MONTHLY.search(text):
        raise ValueError(UNSUPPORTED_MONTHLY_PAYMENT)
    if _UNSUPPORTED.search(text):
        raise ValueError(UNSUPPORTED_PRICE_BOUNDS)
