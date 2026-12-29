"""Unit tests for reading and cleaning messages."""

from datetime import UTC, datetime

import pytest

from consumer.events import CompanyStruckOff, CompanyUpserted, InvalidEvent, parse_event
from tests.messages import make_data, make_message

NINE_AM_MALAYSIA = datetime(2026, 8, 14, 1, 0, tzinfo=UTC)


def test_reads_an_upsert():
    assert parse_event(make_message()) == CompanyUpserted(
        registration_number="SYN-001694",
        updated_at=NINE_AM_MALAYSIA,
        company_name="Maju Kirana Resort Trading",
        nature_of_business="Boutique hotel in Penang",
        state="Pahang",
        industry="Hospitality",
    )


def test_reads_a_strike_off():
    message = make_message(type="company-struck-off", data=None)
    assert parse_event(message) == CompanyStruckOff("SYN-001694", NINE_AM_MALAYSIA)


@pytest.mark.parametrize("number", ["syn-001694", " SYN-001694 "])
def test_tidies_the_registration_number(number):
    event = parse_event(make_message(registrationNumber=number))
    assert event.registration_number == "SYN-001694"


@pytest.mark.parametrize(
    "updated_at",
    [
        "2026-08-14T09:00:00+08:00",
        "2026-08-14T01:00:00Z",
        "2026-08-14T09:00:00",  # no time zone, so we assume Malaysia
        1786669200000,  # milliseconds since 1970
    ],
)
def test_reads_every_time_format(updated_at):
    event = parse_event(make_message(updatedAt=updated_at))
    assert event.updated_at == NINE_AM_MALAYSIA


def test_tidies_the_state():
    event = parse_event(make_message(data=make_data(state="KUALA LUMPUR")))
    assert event.state == "Kuala Lumpur"


def test_blank_description_becomes_none():
    event = parse_event(make_message(data=make_data(natureOfBusiness="  ")))
    assert event.nature_of_business is None


@pytest.mark.parametrize(
    ("message", "reason"),
    [
        (b'{"type": "company-upserted", "data": {"companyName": "Bes', "not valid JSON"),
        (b"null", "not a JSON object"),
        (make_message(registrationNumber=None), "registrationNumber is missing"),
        (make_message(registrationNumber=1756), "registrationNumber is missing or not text"),
        (make_message(registrationNumber="SYN-12"), "registrationNumber is malformed"),
        (make_message(updatedAt=None), "updatedAt is missing"),
        (make_message(updatedAt="yesterday"), "updatedAt is malformed"),
        (make_message(type="company-merged"), "unknown event type"),
        (make_message(data="companyName=Foo; state=Perak"), "data is missing or not an object"),
        (make_message(data=make_data(companyName="")), "companyName is missing or blank"),
        (make_message(data=make_data(companyName="Maju \ud800")), "broken Unicode"),
    ],
)
def test_rejects_a_bad_message(message, reason):
    with pytest.raises(InvalidEvent, match=reason):
        parse_event(message)
