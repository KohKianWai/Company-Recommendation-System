"""Builds messages like the ones in the registry feed."""

import json


def make_data(**changes) -> dict:
    data = {
        "companyName": "Maju Kirana Resort Trading",
        "natureOfBusiness": "Boutique hotel in Penang",
        "state": "Pahang",
        "industry": "Hospitality",
    }
    return data | changes


def make_message(**changes) -> bytes:
    """A valid company-upserted message with some fields changed. None stands in for a missing field."""
    message = {
        "type": "company-upserted",
        "registrationNumber": "SYN-001694",
        "updatedAt": "2026-08-14T09:00:00+08:00",
        "data": make_data(),
    }
    return json.dumps(message | changes).encode()
