from datetime import UTC, datetime, timedelta

CLOCK_SKEW_ALLOWANCE = timedelta(minutes=5)


def to_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    try:
        return value.astimezone(UTC)
    except OverflowError as error:
        raise ValueError("timestamp cannot be expressed in UTC") from error


def sort_key(value: datetime) -> str:
    return to_utc(value).isoformat(timespec="microseconds")


def stored_sort_key(value: str) -> str:
    parsed = datetime.fromisoformat(value)
    try:
        return sort_key(parsed)
    except ValueError:
        limit = datetime.min if parsed.year == 1 else datetime.max
        return sort_key(limit)


def is_future(value: datetime, now: datetime) -> bool:
    return value - now > CLOCK_SKEW_ALLOWANCE
