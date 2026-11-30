from datetime import date
from database import get_connection


def public_profile():
    conn = get_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT blood_bank_name, email, phone, address, city, state, "
            "latitude, longitude "
            "FROM blood_bank_profile ORDER BY id LIMIT 1"
        )
        profile = cursor.fetchone()
        if profile:
            profile["latitude"] = float(profile["latitude"])
            profile["longitude"] = float(profile["longitude"])
        return profile
    finally:
        conn.close()

def save_blood_bank_profile(profile):
    conn = get_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT id FROM blood_bank_profile ORDER BY id LIMIT 1 FOR UPDATE"
        )
        existing = cursor.fetchone()
        values = (
            profile["blood_bank_name"],
            profile["email"],
            profile["phone"],
            profile["address"],
            profile["city"],
            profile["state"],
            profile["latitude"],
            profile["longitude"],
        )
        if existing:
            cursor.execute(
                """
                UPDATE blood_bank_profile
                SET blood_bank_name=%s, email=%s, phone=%s, address=%s,
                    city=%s, state=%s, latitude=%s, longitude=%s
                WHERE id=%s
                """,
                values + (existing["id"],),
            )
        else:
            cursor.execute(
                """
                INSERT INTO blood_bank_profile
                    (blood_bank_name, email, phone, address, city, state,
                     latitude, longitude)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                values,
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
