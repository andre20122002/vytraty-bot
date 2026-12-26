"""Картинка-графік витрат по категоріях (PNG)."""

from __future__ import annotations

import io
from datetime import datetime

from .parser import format_amount
from .reports import period_title, totals_by_category
from .storage import Expense

BAR = "#257de0"          # один колір: категорії підписані, довжина показує суму
TEXT = "#191919"
TEXT_MUTED = "#666666"
SURFACE = "#ffffff"
MAX_ROWS = 10            # решта категорій складається в «Решта»


def chart_rows(items: list[Expense]) -> list[tuple[str, int]]:
    """Категорії від більшої суми до меншої; з хвоста — один рядок «Решта»."""
    rows = totals_by_category(items)
    if len(rows) > MAX_ROWS:
        head, tail = rows[: MAX_ROWS - 1], rows[MAX_ROWS - 1:]
        rows = head + [("Решта", sum(amount for _, amount in tail))]
    return rows


def render_chart(period: str, now: datetime, items: list[Expense]) -> bytes | None:
    """PNG з горизонтальними стовпчиками по категоріях або None, якщо витрат немає."""
    if not items:
        return None

    import matplotlib
    matplotlib.use("Agg")  # без вікна, працює на сервері
    import matplotlib.pyplot as plt

    rows = chart_rows(items)[::-1]                 # найбільша категорія зверху
    total = sum(amount for _, amount in rows)
    names = [name for name, _ in rows]
    values = [amount / 100 for _, amount in rows]
    peak = max(values)

    height = 1.3 + 0.45 * len(rows)
    fig, ax = plt.subplots(figsize=(7.2, height), dpi=150)
    fig.patch.set_facecolor(SURFACE)
    ax.set_facecolor(SURFACE)

    ax.barh(range(len(rows)), values, height=0.62, color=BAR, linewidth=0)
    for y, (_, amount) in enumerate(rows):
        share = round(amount * 100 / total)
        ax.text(amount / 100 + peak * 0.015, y, f"{format_amount(amount)}  ·  {share}%",
                va="center", ha="left", fontsize=10, color=TEXT)

    ax.set_xlim(0, peak * 1.32)
    ax.set_ylim(-0.6, len(rows) - 0.4)
    ax.set_yticks(range(len(names)), names, fontsize=10.5, color=TEXT)
    ax.tick_params(axis="y", length=0, pad=8)
    ax.set_xticks([])
    for side in ("top", "right", "bottom"):
        ax.spines[side].set_visible(False)
    ax.spines["left"].set_color("#d9d9d9")

    top = 1 - 0.85 / height
    fig.text(0.02, 1 - 0.3 / height, f"Витрати: {period_title(period, now)}",
             ha="left", va="center", fontsize=14, fontweight="bold", color=TEXT)
    fig.text(0.02, 1 - 0.62 / height, f"Разом {format_amount(total)}, записів: {len(items)}",
             ha="left", va="center", fontsize=10.5, color=TEXT_MUTED)
    fig.tight_layout(rect=(0, 0, 1, top))

    buffer = io.BytesIO()
    fig.savefig(buffer, format="png", facecolor=SURFACE)
    plt.close(fig)
    return buffer.getvalue()
