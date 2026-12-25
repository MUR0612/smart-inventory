"""The vehicle year is a period: a first year and, when it differs, a last one.

The first year is ``vehicle_year``, the only one of the two that belongs to the identity of an item. The last one is
None for a single year and ``IN_PRODUCTION`` while the car is still made.
"""

from app.core.errors import AppError, ErrorCode

IN_PRODUCTION = 0


def period_end(start: int | None, end: int | None, *place: str) -> int | None:
    """The last year as it is stored. The same year twice is one year. ``place`` names the part of the request."""
    if end is None or end == start:
        return None
    if start is None or (end != IN_PRODUCTION and end < start):
        kind = "period_without_start" if start is None else "period_reversed"
        fields = [{"loc": ["body", *place, "vehicle_year_end"], "type": kind}]
        raise AppError(422, ErrorCode.VALIDATION_ERROR, "Some values are not valid.", {"fields": fields})
    return end


def period_text(start: int | None, end: int | None) -> int | str | None:
    """The value of the portable column: the year itself, "1984-1989", or "2025-" while still in production."""
    if end is None:
        return start
    return f"{start}-" if end == IN_PRODUCTION else f"{start}-{end}"
