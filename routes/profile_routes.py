from flask import Blueprint, jsonify, render_template, request

from config import Config
from services.lifelink_service import public_profile, save_blood_bank_profile
from utils.decorators import jwt_required_dashboard
from utils.validators import validate_blood_bank_profile

profile_bp = Blueprint("profile", __name__)


@profile_bp.get("/profile")
@jwt_required_dashboard
def profile_page():
    profile = {
        "blood_bank_id": Config.DEFAULT_BLOOD_BANK_ID,
        "associated_hospital": Config.DEFAULT_ASSOCIATED_HOSPITAL,
        "blood_bank_name": Config.DEFAULT_BLOOD_BANK_NAME,
        "phone": Config.DEFAULT_BLOOD_BANK_PHONE,
        "email": Config.DEFAULT_BLOOD_BANK_EMAIL,
        "address": Config.DEFAULT_BLOOD_BANK_ADDRESS,
        "city": Config.DEFAULT_BLOOD_BANK_CITY,
        "state": Config.DEFAULT_BLOOD_BANK_STATE,
        "latitude": Config.DEFAULT_BLOOD_BANK_LATITUDE,
        "longitude": Config.DEFAULT_BLOOD_BANK_LONGITUDE,
    }
    profile.update(public_profile() or {})
    return render_template("profile.html", profile=profile)


@profile_bp.put("/api/dashboard/profile")
@jwt_required_dashboard
def update_profile():
    try:
        profile = validate_blood_bank_profile(request.get_json(silent=True))
    except ValueError as exc:
        return jsonify(success=False, error=str(exc)), 400

    save_blood_bank_profile(profile)
    return jsonify(success=True, profile=profile)
