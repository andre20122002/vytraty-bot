"""Розбір повідомлень на зразок «кава 80», «80 таксі», «обід 245,50 грн #їжа»."""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

MAX_AMOUNT_KOP = 100_000_000 * 100  # 100 млн грн: більше вважаємо помилкою вводу

_CURRENCY = r"(?:грн\.?|гривень|гривні|гривня|uah|₴)"
_NUMBER = re.compile(rf"^(\d+(?:[.,]\d{{1,2}})?){_CURRENCY}?$", re.IGNORECASE)
_CURRENCY_WORD = re.compile(rf"^{_CURRENCY}$", re.IGNORECASE)
_TAG = re.compile(r"#([\w'’ʼ-]+)", re.UNICODE)


@dataclass(frozen=True)
class ParsedExpense:
    description: str
    amount_kop: int  # сума в копійках, щоб не було похибок округлення
    category: str | None = None  # задана вручну через #категорія


def _to_kop(token: str) -> int | None:
    match = _NUMBER.match(token)
    if not match:
        return None
    try:
        value = Decimal(match.group(1).replace(",", "."))
    except InvalidOperation:
        return None
    kop = int((value * 100).to_integral_value())
    if kop <= 0 or kop > MAX_AMOUNT_KOP:
        return None
    return kop


def parse_expense(text: str) -> ParsedExpense | None:
    """Повертає ParsedExpense або None, якщо в тексті немає «назва сума»."""
    if not text:
        return None
    text = text.strip()
    if text.startswith("/"):
        return None

    tags = _TAG.findall(text)
    category = tags[0].replace("’", "'").replace("ʼ", "'") if tags else None
    text = _TAG.sub(" ", text)

    tokens = [t.strip(":=") for t in text.split()]
    tokens = [t for t in tokens if t and not re.fullmatch(r"[-–—]+", t)]
    # «кава 80 грн» -> прибираємо окреме слово валюти
    tokens = [t for t in tokens if not _CURRENCY_WORD.match(t)]
    if len(tokens) < 2:
        return None

    amount = _to_kop(tokens[-1])
    if amount is not None:
        rest = tokens[:-1]
    else:
        amount = _to_kop(tokens[0])
        if amount is None:
            return None
        rest = tokens[1:]

    description = " ".join(rest).strip(" ,.:;-–—")
    if not description or _to_kop(description) is not None:
        return None
    return ParsedExpense(description=description, amount_kop=amount, category=category)


def format_amount(kop: int) -> str:
    """12345 -> «123,45 грн», 120000 -> «1 200 грн»."""
    sign = "-" if kop < 0 else ""
    kop = abs(kop)
    hryvnias, rest = divmod(kop, 100)
    whole = f"{hryvnias:,}".replace(",", " ")
    if rest:
        return f"{sign}{whole},{rest:02d} грн"
    return f"{sign}{whole} грн"
