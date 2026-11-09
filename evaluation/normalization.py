import re
import unicodedata
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

CHINESE_DIGITS = {
    "零": 0,
    "〇": 0,
    "一": 1,
    "壹": 1,
    "二": 2,
    "贰": 2,
    "两": 2,
    "三": 3,
    "叁": 3,
    "四": 4,
    "肆": 4,
    "五": 5,
    "伍": 5,
    "六": 6,
    "陆": 6,
    "七": 7,
    "柒": 7,
    "八": 8,
    "捌": 8,
    "九": 9,
    "玖": 9,
}
SMALL_UNITS = {"十": 10, "拾": 10, "百": 100, "佰": 100, "千": 1000, "仟": 1000}
LARGE_UNITS = {"万": 10_000, "亿": 100_000_000}


def text_value(value: Any, *, normalized: bool = False) -> Any:
    if not isinstance(value, dict):
        return value
    if normalized:
        return value.get("normalized", value.get("normalized_value", value.get("raw", value.get("value"))))
    return value.get("raw", value.get("value", value.get("normalized")))


def normalize_text(value: Any) -> str:
    text = unicodedata.normalize("NFKC", str(value or "")).strip()
    return re.sub(r"\s+", "", text).replace("，", ",").replace("：", ":")


def chinese_integer(text: str) -> int | None:
    if not text or any(char not in CHINESE_DIGITS | SMALL_UNITS | LARGE_UNITS for char in text):
        return None
    total = section = number = 0
    for char in text:
        if char in CHINESE_DIGITS:
            number = CHINESE_DIGITS[char]
        elif char in SMALL_UNITS:
            section += (number or 1) * SMALL_UNITS[char]
            number = 0
        else:
            section += number
            total += section * LARGE_UNITS[char]
            section = number = 0
    return total + section + number


def normalize_amount(value: Any) -> str | None:
    currency = "CNY"
    if isinstance(value, dict):
        currency = str(value.get("currency") or "CNY").upper()
        raw = value.get(
            "normalized",
            value.get("normalized_value", value.get("raw", value.get("value"))),
        )
    else:
        raw = value
    text = normalize_text(raw)
    if not text:
        return None
    if any(token in text.upper() for token in ("USD", "美元")):
        currency = "USD"
    elif any(token in text.upper() for token in ("EUR", "欧元")):
        currency = "EUR"
    match = re.search(r"\d[\d,]*(?:\.\d+)?", text)
    number: Decimal | None = None
    if match:
        try:
            number = Decimal(match.group().replace(",", ""))
            if "万元" in text and number < 10_000:
                number *= 10_000
        except InvalidOperation:
            number = None
    if number is None:
        chinese = re.search(r"[零〇一壹二贰两三叁四肆五伍六陆七柒八捌九玖十拾百佰千仟万亿]+", text)
        parsed = chinese_integer(chinese.group()) if chinese else None
        number = Decimal(parsed) if parsed is not None else None
    if number is None:
        return None
    rendered = format(number.normalize(), "f") if number else "0"
    return f"{rendered} {currency}"


def normalize_date(value: Any) -> str | None:
    text = normalize_text(text_value(value, normalized=True))
    match = re.search(r"(20\d{2})[年/\-.](\d{1,2})[月/\-.](\d{1,2})", text)
    if not match:
        return None
    year, month, day = (int(part) for part in match.groups())
    try:
        parsed = date(year, month, day)
    except ValueError:
        return None
    return parsed.isoformat()


def normalize_payment_term(value: Any) -> str:
    text = normalize_text(text_value(value, normalized=False))
    if not text:
        return ""
    number_match = re.search(r"(\d+)个?(?:自然日|工作日|日|天|个月|月)", text)
    days = None
    if number_match:
        amount = int(number_match.group(1))
        unit = number_match.group()
        days = amount * 30 if "月" in unit else amount
    elif "六个月" in text or "半年" in text:
        days = 180
    elif "三个月" in text:
        days = 90
    milestone = (
        "ACCEPTANCE"
        if "验收" in text
        else "SETTLEMENT"
        if "结算" in text
        else "INVOICE"
        if "发票" in text
        else "PAYMENT"
    )
    return f"{milestone}:{days}_DAYS" if days is not None else text


def normalize_element(field: str, value: Any, *, exact: bool = False) -> str | None:
    raw = text_value(value, normalized=not exact)
    if raw is None or raw == "":
        return None
    if exact:
        return str(text_value(value, normalized=False)).strip()
    if field == "amount":
        return normalize_amount(value)
    if field in {"signing_date", "start_date", "end_date", "performance_start_date", "performance_end_date"}:
        return normalize_date(value)
    if field in {"payment_cycle", "payment_term"}:
        return normalize_payment_term(value)
    return normalize_text(raw)
