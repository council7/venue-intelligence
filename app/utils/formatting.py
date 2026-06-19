"""Display formatting helpers."""


def fmt_delta(pct: float | None) -> str | None:
    return f"{pct:+.1f}%" if pct is not None else None


def fmt_currency(value: float, decimals: int = 0) -> str:
    if decimals:
        return f"${value:,.{decimals}f}"
    return f"${value:,.0f}"
