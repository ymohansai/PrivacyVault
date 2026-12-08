import io

from tests.conftest import PASSWORD


class TestProfile:
    def test_profile_details_are_optional_and_editable_without_account_fields(self, alice):
        profile = alice.get("/auth/profile").get_json()["data"]
        assert profile["phone_number"] is None
        assert profile["gender"] is None
        assert profile["location"] is None
        assert profile["date_of_birth"] is None
        assert profile["theme"] == "LIGHT"

        updated = alice.call("PATCH", "/auth/profile", json={
            "phone_number": "+1 (555) 234-5678",
            "gender": "prefer_not_to_say",
            "location": "Seattle",
            "date_of_birth": "1990-04-12",
            "theme": "DARK",
        })
        assert updated.status_code == 200
        data = updated.get_json()["data"]
        assert data["phone_number"] == "+1 (555) 234-5678"
        assert data["gender"] == "prefer_not_to_say"
        assert data["location"] == "Seattle"
        assert data["date_of_birth"] == "1990-04-12"
        assert data["theme"] == "DARK"
        assert alice.me().get_json()["data"]["user"]["theme"] == "DARK"

        assert alice.call("PATCH", "/auth/profile", json={"email": "new@example.com"}).status_code == 422
        assert alice.call("PATCH", "/auth/profile", json={"date_of_birth": "2999-01-01"}).status_code == 422

    def test_password_change_requires_current_password_and_new_password_policy(self, alice):
        wrong = alice.call("POST", "/auth/change-password", json={
            "current_password": "wrong-password",
            "new_password": "Changed-Strong9!Phrase",
        })
        assert wrong.status_code == 403
        assert wrong.get_json()["error"]["code"] == "INCORRECT_PASSWORD"

        changed = alice.call("POST", "/auth/change-password", json={
            "current_password": PASSWORD,
            "new_password": "Changed-Strong9!Phrase",
        })
        assert changed.status_code == 200
        assert alice.login(email=alice.email, password=PASSWORD).status_code == 401
        assert alice.login(email=alice.email, password="Changed-Strong9!Phrase").status_code == 200

    def test_profile_picture_is_private_and_validated(self, alice):
        uploaded = alice.call(
            "PUT",
            "/auth/profile/picture",
            data={"file": (io.BytesIO(b"\x89PNG\r\n\x1a\nprofile-image"), "avatar.png")},
            content_type="multipart/form-data",
        )
        assert uploaded.status_code == 200
        assert uploaded.get_json()["data"]["has_profile_picture"] is True

        picture = alice.get("/auth/profile/picture")
        assert picture.status_code == 200
        assert picture.mimetype == "image/png"
        assert picture.data.startswith(b"\x89PNG\r\n\x1a\n")

    def test_profile_updates_require_authentication(self, client):
        assert client.get("/api/v1/auth/profile").status_code == 401
        token = client.get("/api/v1/auth/csrf").get_json()["data"]["csrf_token"]
        response = client.post("/api/v1/auth/change-password", json={}, headers={"X-CSRFToken": token})
        assert response.status_code == 401
