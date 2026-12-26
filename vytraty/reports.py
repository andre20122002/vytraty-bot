"""Звіти за день, тиждень і місяць."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, tzinfo

from .parser import format_amount
from .storage import Expense, Storage

PERIOD_TITLES = {"today": "Сьогодні", "week": "Цей тиждень", "month": "Цей місяць"}

MONTHS = ["січень", "лютий", "березень", "квітень", "травень", "червень", "липень",
          "серпень", "вересень", "жовтень", "листопад", "грудень"]


def period_bounds(period: str, now: datetime) -> tuple[datetime, datetime]:
    """Початок і кінець періоду в часовому поясі now.

    Тиждень починається з понеділка, місяць — з 1-го числа.
    """
    if now.tzinfo is None:
        raise ValueError("Потрібен час із часовим поясом")
    day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if period == "today":
        start = day
        end = start + timedelta(days=1)
    elif period == "week":
        start = day - timedelta(days=day.weekday())
        end = start + timedelta(days=7)
    elif period == "month":
        start = day.replace(day=1)
        end = (start + timedelta(days=32)).replace(day=1)
    else:
        raise ValueError(f"Невідомий період: {period}")
    # replace() зберігає tzinfo, тож межі коректні й для зміни літнього часу
    return start, end


def totals_by_category(items: list[Expense]) -> list[tuple[str, int]]:
    """[(категорія, сума)], від найбільшої суми до найменшої."""
    sums: dict[str, int] = defaultdict(int)
    for item in items:
        sums[item.category] += item.amount_kop
    return sorted(sums.items(), key=lambda pair: (-pair[1], pair[0]))


def period_title(period: str, now: datetime) -> str:
    start, end = period_bounds(period, now)
    if period == "today":
        return f"Сьогодні, {start:%d.%m}"
    if period == "week":
        return f"Тиждень {start:%d.%m}–{end - timedelta(days=1):%d.%m}"
    return f"{MONTHS[start.month - 1].capitalize()} {start.year}"


def format_report(period: str, now: datetime, items: list[Expense]) -> str:
    title = period_title(period, now)
    if not items:
        return f"📊 {title}\n\nВитрат поки немає."
    total = sum(i.amount_kop for i in items)
    lines = [f"📊 {title}", ""]
    for category, amount in totals_by_category(items):
        share = round(amount * 100 / total)
        lines.append(f"• {category}: {format_amount(amount)} ({share}%)")
    lines += ["", f"Разом: {format_amount(total)}, записів: {len(items)}"]
    if period != "today":
        start, end = period_bounds(period, now)
        days = min((now - start).days + 1, (end - start).days)
        if days > 1:
            lines.append(f"У середньому за день: {format_amount(round(total / days))}")
    return "\n".join(lines)


def build_report(storage: Storage, user_id: int, period: str, now: datetime) -> str:
    start, end = period_bounds(period, now)
    return format_report(period, now, storage.between(user_id, start, end))


def format_list(items: list[Expense], tz: tzinfo) -> str:
    if not items:
        return "Записів поки немає."
    lines = ["🧾 Останні записи:", ""]
    for item in items:
        local = item.created_at.astimezone(tz)
        lines.append(f"{local:%d.%m %H:%M} · {item.description} — "
                     f"{format_amount(item.amount_kop)} ({item.category})")
    return "\n".join(lines)
