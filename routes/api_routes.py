from flask import Blueprint, jsonify, request
from datetime import date
from math import asin, cos, radians, sin, sqrt
from config import Config
from database import fetch_all, fetch_one, get_connection
from utils.decorators import lifelink_api_required
from utils.validators import validate_inventory
from services.inventory_service import create_inventory, update_inventory_units
from services.lifelink_service import public_profile

api_bp = Blueprint("api", __name__, url_prefix="/api/v1")


def public_blood_bank_details(profile, hospital_coordinates=None):
    blood_bank = {
        "blood_bank_id": Config.DEFAULT_BLOOD_BANK_ID,
        "name": (profile.get("blood_bank_name") if profile else None)
        or Config.DEFAULT_BLOOD_BANK_NAME,
        "city": (profile.get("city") if profile else None)
        or Config.DEFAULT_BLOOD_BANK_CITY,
        "latitude": (
            profile.get("latitude", Config.DEFAULT_BLOOD_BANK_LATITUDE)
            if profile else Config.DEFAULT_BLOOD_BANK_LATITUDE
        ),
        "longitude": (
            profile.get("longitude", Config.DEFAULT_BLOOD_BANK_LONGITUDE)
            if profile else Config.DEFAULT_BLOOD_BANK_LONGITUDE
        ),
    }
    if hospital_coordinates is not None:
        hospital_latitude, hospital_longitude = hospital_coordinates
        latitude_difference = radians(blood_bank["latitude"] - hospital_latitude)
        longitude_difference = radians(blood_bank["longitude"] - hospital_longitude)
        haversine = (
            sin(latitude_difference / 2) ** 2
            + cos(radians(hospital_latitude))
            * cos(radians(blood_bank["latitude"]))
            * sin(longitude_difference / 2) ** 2
        )
        blood_bank["distance_km"] = round(
            6371.0088 * 2 * asin(sqrt(min(1.0, haversine))),
            2,
        )
    return blood_bank


def parse_hospital_coordinates():
    latitude = request.args.get("hospital_latitude")
    longitude = request.args.get("hospital_longitude")
    if latitude is None and longitude is None:
        return None
    if latitude is None or longitude is None:
        raise ValueError(
            "hospital_latitude and hospital_longitude must be provided together"
        )
    try:
        latitude = float(latitude)
        longitude = float(longitude)
    except ValueError:
        raise ValueError("Hospital coordinates must be numbers")
    if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
        raise ValueError("Hospital coordinates are out of range")
    return latitude, longitude


def log_api(response_status):
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO api_logs (endpoint, request_method, response_status) VALUES (%s,%s,%s)",
            (request.path, request.method, response_status),
        )
        conn.commit()
    finally:
        conn.close()


@api_bp.get("/inventory")
def public_inventory():
    conditions = ["expiry_date >= %s"]
    params = [date.today()]
    blood_group = request.args.get("blood_group")
    city = request.args.get("city")
    component = request.args.get("component_type")
    available_only = request.args.get("available_only", "true").lower() != "false"
    if blood_group:
        conditions.append("blood_group=%s")
        params.append(blood_group)
    if city:
        conditions.append("city=%s")
        params.append(city)
    if component:
        conditions.append("component_type=%s")
        params.append(component)
    if available_only:
        conditions.append("available_units > 0")
    conditions.append("status <> 'Unavailable'")
    rows = fetch_all(
        "SELECT id, blood_group, component_type, available_units, city, source, "
        "expiry_date, status FROM inventory WHERE " + " AND ".join(conditions) +
        " ORDER BY expiry_date ASC",
        tuple(params),
    )
    profile = public_profile()
    inventory = [
        {
            "inventory_id": row["id"],
            "blood_group": row["blood_group"],
            "component_type": row["component_type"],
            "available_units": row["available_units"],
            "city": row["city"],
            "source": row["source"],
            "expiry_date": row["expiry_date"].isoformat(),
            "status": row["status"].lower(),
        }
        for row in rows
    ]
    response = jsonify(
        success=True,
        blood_bank=public_blood_bank_details(profile),
        inventory=inventory,
    )
    log_api(200)
    return response


@api_bp.get("/inventory/availability")
def availability():
    blood_group = request.args.get("blood_group")
    city = request.args.get("city")
    component = request.args.get("component_type")
    try:
        hospital_coordinates = parse_hospital_coordinates()
    except ValueError as exc:
        log_api(400)
        return jsonify(success=False, error=str(exc)), 400
    if not blood_group:
        log_api(400)
        return jsonify(success=False, error="blood_group is required"), 400
    conditions = [
        "blood_group=%s", "expiry_date >= %s",
        "available_units > 0", "status <> 'Unavailable'",
    ]
    params = [blood_group, date.today()]
    if city:
        conditions.append("city=%s")
        params.append(city)
    if component:
        conditions.append("component_type=%s")
        params.append(component)
    row = fetch_one(
        "SELECT COALESCE(SUM(available_units),0) AS total_available "
        "FROM inventory WHERE " + " AND ".join(conditions),
        tuple(params),
    )
    profile = public_profile()
    blood_bank = public_blood_bank_details(profile, hospital_coordinates)
    response = jsonify(
        success=True,
        blood_group=blood_group,
        city=city or (
            profile.get("city") if profile else None
        ) or Config.DEFAULT_BLOOD_BANK_CITY,
        component_type=component or "Any",
        total_available_units=row["total_available"],
        blood_bank=blood_bank,
    )
    log_api(200)
    return response


@api_bp.post("/inventory")
@lifelink_api_required
def add_via_api():
    try:
        data = validate_inventory(request.get_json(silent=True) or {})
        inventory_id = create_inventory(data)
        log_api(201)
        return jsonify(success=True, inventory_id=inventory_id), 201
    except ValueError as exc:
        log_api(400)
        return jsonify(success=False, error=str(exc)), 400
    except Exception:
        log_api(500)
        return jsonify(success=False, error="Could not save inventory"), 500


@api_bp.put("/inventory/<int:inventory_id>")
@lifelink_api_required
def update_via_api(inventory_id):
    data = request.get_json(silent=True) or {}
    try:
        available = int(data["available_units"])
        status = update_inventory_units(
            inventory_id, available,
            str(data.get("change_reason", "Updated through LifeLink API")),
        )
        if status is None:
            log_api(404)
            return jsonify(success=False, error="Inventory batch not found"), 404
        log_api(200)
        return jsonify(success=True, status=status)
    except (KeyError, TypeError, ValueError) as exc:
        log_api(400)
        return jsonify(success=False, error=str(exc)), 400


@api_bp.get("/blood-bank/profile")
def profile():
    profile = public_profile()
    log_api(200)
    if not profile:
        return jsonify(success=False, error="Blood bank profile not configured"), 404
    profile["blood_bank_id"] = Config.DEFAULT_BLOOD_BANK_ID
    profile["associated_hospital"] = Config.DEFAULT_ASSOCIATED_HOSPITAL
    return jsonify(success=True, blood_bank=profile)