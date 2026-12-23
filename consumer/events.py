import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone
from typing import Any, Final

MALAYSIA_TIME: Final = timezone(timedelta(hours=8))
REGISTRATION_NUMBER: Final = re.compile(r"SYN-[0-9]{6}")


class InvalidEvent(Exception):
    """The message can't be used. The text says why."""


@dataclass(frozen=True)
class CompanyUpserted:
    registration_number: str
    updated_at: datetime
    company_name: str
    nature_of_business: str | None
    state: str | None
    industry: str | None


@dataclass(frozen=True)
class CompanyStruckOff:
    registration_number: str
    updated_at: datetime


def parse_event(body: bytes) -> CompanyUpserted | CompanyStruckOff:
    """Parse and normalise one message. Raises InvalidEvent if it can't be used."""
    try:
        event = json.loads(body)
    except ValueError as error:  # covers both bad JSON and bad UTF-8
        raise InvalidEvent(f"not valid JSON: {error}") from error
    if not isinstance(event, dict):
        raise InvalidEvent("message is not a JSON object")

    registration_number = _parse_registration_number(event.get("registrationNumber"))
    updated_at = _parse_updated_at(event.get("updatedAt"))

    match event.get("type"):
        case "company-struck-off":
            return CompanyStruckOff(registration_number, updated_at)
        case "company-upserted":
            return _parse_upsert(registration_number, updated_at, event.get("data"))
        case other:
            raise InvalidEvent(f"unknown event type: {other!r}")


def _parse_upsert(registration_number: str, updated_at: datetime, data: Any) -> CompanyUpserted:
    if not isinstance(data, dict):
        raise InvalidEvent("data is missing or not an object")
    company_name = _parse_text(data, "companyName")
    if company_name is None:
        raise InvalidEvent("companyName is missing or blank")
    state = _parse_text(data, "state")
    return CompanyUpserted(
        registration_number=registration_number,
        updated_at=updated_at,
        company_name=company_name,
        nature_of_business=_parse_text(data, "natureOfBusiness"),
        state=state.title() if state else None,
        industry=_parse_text(data, "industry"),
    )


def _parse_registration_number(value: Any) -> str:
    # Integers are rejected on purpose. Padding 1756 to SYN-001756 looks tempting, but those
    # events carry junk ("X", "Trading") that would overwrite a real company.
    if not isinstance(value, str):
        raise InvalidEvent(f"registrationNumber is missing or not text: {value!r}")
    normalised = value.strip().upper()
    if not REGISTRATION_NUMBER.fullmatch(normalised):
        raise InvalidEvent(f"registrationNumber is malformed: {value!r}")
    return normalised


def _parse_updated_at(value: Any) -> datetime:
    """Return the source time in UTC. Accepts ISO 8601 text or epoch milliseconds."""
    try:
        if isinstance(value, int) and not isinstance(value, bool):
            return datetime.fromtimestamp(value / 1000, UTC)
        if isinstance(value, str):
            parsed = datetime.fromisoformat(value)
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=MALAYSIA_TIME)
            return parsed.astimezone(UTC)
    except (ValueError, OverflowError, OSError) as error:
        raise InvalidEvent(f"updatedAt is malformed: {value!r}") from error
    raise InvalidEvent(f"updatedAt is missing or has the wrong type: {value!r}")


def _parse_text(data: dict[str, Any], key: str) -> str | None:
    """Return the trimmed text, or None if it is absent, null or blank."""
    value = data.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise InvalidEvent(f"{key} is not text: {value!r}")
    # Both are legal in JSON but can't be stored in a Postgres text column.
    if "\x00" in value or any("\ud800" <= character <= "\udfff" for character in value):
        raise InvalidEvent(f"{key} contains a NUL or broken Unicode character: {value!r}")
    return value.strip() or None
