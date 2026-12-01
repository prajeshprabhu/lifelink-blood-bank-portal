import os
import unittest
from unittest.mock import patch

from flask import Flask
from flask_jwt_extended import JWTManager, create_access_token

from routes.profile_routes import profile_bp


PROFILE = {
    "blood_bank_name": "Canara Blood",
    "phone": "+91-9672424967",
    "city": "Mangalore",
    "email": "lifelinkcanara@gmail.com",
    "address": "Bunder, Mangalore",
    "state": "Karnataka",
    "latitude": 13.0688,
    "longitude": 74.9936,
}


class BloodBankProfileRouteTests(unittest.TestCase):
    def setUp(self):
        project_root = os.path.dirname(os.path.dirname(__file__))
        app = Flask(
            __name__,
            template_folder=os.path.join(project_root, "templates"),
            static_folder=os.path.join(project_root, "static"),
        )
        app.config.update(
            JWT_SECRET_KEY="test-secret-that-is-at-least-thirty-two-bytes",
            JWT_TOKEN_LOCATION=["cookies"],
            JWT_COOKIE_CSRF_PROTECT=False,
        )
        JWTManager().init_app(app)
        app.register_blueprint(profile_bp)
        self.client = app.test_client()

    def authenticate(self):
        with self.client.application.app_context():
            token = create_access_token("admin")
        self.client.set_cookie("access_token_cookie", token)

    @patch("routes.profile_routes.public_profile", return_value=PROFILE)
    def test_profile_page_requires_authentication_and_loads_profile(self, public_profile):
        response = self.client.get("/profile")
        self.assertEqual(response.status_code, 401)

        self.authenticate()
        response = self.client.get("/profile")

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            b'id="blood_bank_id" type="text" value="lifelink-canara-blood-001" readonly',
            response.data,
        )
        self.assertIn(
            b'id="associated_hospital" type="text" value="" readonly',
            response.data,
        )
        self.assertIn(b"lifelink-canara-blood-001", response.data)
        self.assertIn(b'value="" readonly', response.data)
        self.assertIn(b"Associated Hospital", response.data)
        self.assertIn(b"Contact &amp; Location", response.data)
        self.assertIn(b"Identity", response.data)
        self.assertIn(b'href="/profile"', response.data)
        self.assertIn(b"Blood Bank Profile", response.data)
        self.assertIn(b"Canara Blood", response.data)
        self.assertIn(b"+91-9672424967", response.data)
        self.assertIn(b"lifelinkcanara@gmail.com", response.data)
        self.assertIn(b"Bunder, Mangalore", response.data)
        self.assertIn(b'name="email"', response.data)
        self.assertIn(b'name="address"', response.data)
        self.assertIn(b'name="latitude"', response.data)
        self.assertIn(b'name="longitude"', response.data)
        self.assertIn(b"13.0688", response.data)
        self.assertIn(b"74.9936", response.data)
        self.assertIn(b'<option value="Mangalore"', response.data)
        self.assertNotIn(b'<option value="Mangaluru"', response.data)
        self.assertNotIn(b"name=\"blood_bank_id\"", response.data)
        self.assertNotIn(b'name="associated_hospital"', response.data)

    @patch("routes.profile_routes.save_blood_bank_profile")
    def test_authenticated_admin_can_save_profile(self, save_profile):
        self.authenticate()

        payload = dict(
            PROFILE,
            blood_bank_id="another-id",
            associated_hospital="Some Hospital",
        )
        response = self.client.put("/api/dashboard/profile", json=payload)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["profile"], PROFILE)
        save_profile.assert_called_once_with(PROFILE)

    @patch("routes.profile_routes.save_blood_bank_profile")
    def test_rejects_invalid_profile_without_saving(self, save_profile):
        self.authenticate()
        invalid_profile = dict(PROFILE, phone="not a phone")

        response = self.client.put("/api/dashboard/profile", json=invalid_profile)

        self.assertEqual(response.status_code, 400)
        save_profile.assert_not_called()

    @patch("routes.profile_routes.save_blood_bank_profile")
    def test_rejects_out_of_range_coordinates(self, save_profile):
        self.authenticate()
        invalid_profile = dict(PROFILE, latitude=91)

        response = self.client.put("/api/dashboard/profile", json=invalid_profile)

        self.assertEqual(response.status_code, 400)
        self.assertIn("Latitude must be between -90 and 90", response.get_json()["error"])
        save_profile.assert_not_called()


if __name__ == "__main__":
    unittest.main()
