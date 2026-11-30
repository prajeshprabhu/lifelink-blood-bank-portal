import re
from datetime import date, timedelta
from math import isfinite

from config import Config

BLOOD_GROUPS = {"A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"}
COMPONENT_TYPES = {"Whole Blood", "Red Blood Cells", "Platelets", "Plasma"}
WHOLE_BLOOD_EXPIRY_DAYS = 42
SOURCES = {
    "Direct Blood Donation", "Blood Donation Camp", "Hospital",
    "Blood Bank Transfer", "Other",
}


def parse_date(value, field):
    try:
        parsed = date.fromisoformat(str(value))
    except (TypeError, ValueError):
        raise ValueError(f"{field} must be a valid date")
    return parsed


def validate_inventory(payload, require_all=True):
    if not isinstance(payload, dict):
        raise ValueError("Request body must be a JSON object")

    required = [
        "blood_group", "units_collected", "donor_name", "donor_phone",
        "city", "source", "donation_date",
    ]
    if require_all:
        missing = [field for field in required if payload.get(field) in (None, "")]
        if missing:
            raise ValueError("Missing required fields: " + ", ".join(missing))

    if payload.get("blood_group") not in BLOOD_GROUPS:
        raise ValueError("Invalid blood group")
    component_type = payload.get("component_type", "Whole Blood")
    if component_type not in COMPONENT_TYPES:
        raise ValueError("Invalid component type")
    if payload.get("source") not in SOURCES:
        raise ValueError("Invalid donation source")

    phone = str(payload.get("donor_phone", "")).strip()
    if not re.fullmatch(r"\+?[0-9][0-9\- ]{7,14}[0-9]", phone):
        raise ValueError("Invalid donor phone number")

    try:
        units = int(payload["units_collected"])
    except (TypeError, ValueError, KeyError):
        raise ValueError("Units collected must be a positive integer")
    if units < 1:
        raise ValueError("Units collected must be a positive integer")

    donation = parse_date(payload["donation_date"], "Donation date")
    collection = parse_date(
        payload.get("collection_date", donation), "Collection date"
    )
    expiry = parse_date(
        payload.get(
            "expiry_date", donation + timedelta(days=WHOLE_BLOOD_EXPIRY_DAYS)
        ),
        "Expiry date",
    )
    if donation > collection:
        raise ValueError("Donation date cannot be after collection date")
    if expiry <= collection:
        raise ValueError("Expiry date must be after collection date")

    if not str(payload.get("donor_name", "")).strip():
        raise ValueError("Donor name is required")
    if not str(payload.get("city", "")).strip():
        raise ValueError("City is required")

    return {
        "blood_group": payload["blood_group"].strip(),
        "component_type": component_type.strip(),
        "units_collected": units,
        "donor_name": str(payload["donor_name"]).strip(),
        "donor_phone": phone,
        "city": str(payload["city"]).strip(),
        "source": payload["source"].strip(),
        "donation_date": donation,
        "collection_date": collection,
        "expiry_date": expiry,
        "remarks": str(payload.get("remarks", "")).strip(),
    }

def validate_blood_bank_profile(payload):
    if not isinstance(payload, dict):
        raise ValueError("Request body must be a JSON object")

    required_fields = {
        "blood_bank_name": 255,
        "phone": 30,
        "city": 100,
    }
    profile = {}
    for field, max_length in required_fields.items():
        value = payload.get(field)
        label = field.replace("_", " ").capitalize()
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{label} is required")
        value = value.strip()
        if len(value) > max_length:
            raise ValueError(f"{label} must be {max_length} characters or fewer")
        profile[field] = value

    if not re.fullmatch(r"\+?[0-9][0-9\- ]{5,27}[0-9]", profile["phone"]):
        raise ValueError("Phone must be a valid phone number")

    optional_fields = {
        "email": 255,
        "address": 255,
        "state": 100,
    }
    for field, max_length in optional_fields.items():
        value = payload.get(field, "")
        if value is None:
            value = ""
        if not isinstance(value, str):
            raise ValueError(f"{field.replace('_', ' ').capitalize()} must be text")
        value = value.strip()
        if len(value) > max_length:
            label = field.replace("_", " ").capitalize()
            raise ValueError(
                f"{label} must be {max_length} characters or fewer"
            )
        profile[field] = value

    if profile["email"] and not re.fullmatch(
        r"[^@\s]+@[^@\s]+\.[^@\s]+", profile["email"]
    ):
        raise ValueError("Email must be a valid email address")

    for field, minimum, maximum in (
        ("latitude", -90, 90),
        ("longitude", -180, 180),
    ):
        label = field.capitalize()
        try:
            coordinate = float(
                payload.get(
                    field,
                    getattr(Config, f"DEFAULT_BLOOD_BANK_{field.upper()}"),
                )
            )
        except (TypeError, ValueError):
            raise ValueError(f"{label} must be a number")
        if not isfinite(coordinate) or not minimum <= coordinate <= maximum:
            raise ValueError(f"{label} must be between {minimum} and {maximum}")
        profile[field] = coordinate

    return profile
