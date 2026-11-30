from datetime import timedelta

from django.conf import settings
from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework import status
from rest_framework.test import APITestCase

from apps.auths.models import User
from apps.auths.views import ACCESS_TOKEN_HEADER, REFRESH_TOKEN_HEADER


class UserAuthAPITests(APITestCase):
    REGISTER_URL = "/api/auths/v1/users/register"
    LOGIN_URL = "/api/auths/v1/users/login"
    TOKEN_REFRESH_URL = "/api/auths/v1/token/refresh"
    ME_URL = "/api/auths/v1/users/me"
    VALID_PASSWORD = "StrongPassword123!"

    def test_simple_jwt_lifetimes_configured(self) -> None:
        self.assertEqual(settings.ACCESS_TOKEN_LIFETIME, timedelta(minutes=15))
        self.assertEqual(settings.REFRESH_TOKEN_LIFETIME, timedelta(days=1))
        self.assertEqual(
            settings.SIMPLE_JWT["ACCESS_TOKEN_LIFETIME"], timedelta(minutes=15)
        )
        self.assertEqual(
            settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"], timedelta(days=1)
        )

    def test_register_success_lowercases_email_hashes_password_and_single_insert(
        self,
    ) -> None:
        payload = {
            "email": "Emily.Johnson@Example.COM",
            "first_name": "Emily",
            "last_name": "Johnson",
            "password": self.VALID_PASSWORD,
        }

        with CaptureQueriesContext(connection) as queries:
            response = self.client.post(self.REGISTER_URL, payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            set(response.data.keys()),
            {"id", "email", "first_name", "last_name"},
        )
        self.assertEqual(response.data["email"], "emily.johnson@example.com")
        self.assertEqual(response.data["first_name"], "Emily")
        self.assertEqual(response.data["last_name"], "Johnson")
        self.assertNotIn("password", response.data)

        insert_queries = [
            q for q in queries if q["sql"].lstrip().upper().startswith("INSERT")
        ]
        self.assertEqual(len(insert_queries), 1)

        user = User.objects.get(id=response.data["id"])
        self.assertEqual(user.email, "emily.johnson@example.com")
        self.assertNotEqual(user.password, self.VALID_PASSWORD)
        self.assertTrue(user.check_password(self.VALID_PASSWORD))

    def test_register_duplicate_email_case_insensitive_returns_400(self) -> None:
        User.objects.create_user(
            email="emily@example.com",
            first_name="Emily",
            last_name="Johnson",
            password=self.VALID_PASSWORD,
        )

        payload = {
            "email": "Emily@Example.com",
            "first_name": "Emily",
            "last_name": "Johnson",
            "password": self.VALID_PASSWORD,
        }
        response = self.client.post(self.REGISTER_URL, payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", response.data)

    def test_register_weak_password_returns_400_with_validator_messages(self) -> None:
        payload = {
            "email": "weak@example.com",
            "first_name": "Weak",
            "last_name": "User",
            "password": "12345678",
        }
        response = self.client.post(self.REGISTER_URL, payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("password", response.data)
        self.assertGreaterEqual(len(response.data["password"]), 2)

    def test_login_success_tokens_in_headers_and_case_insensitive_email(self) -> None:
        user = User.objects.create_user(
            email="emily.johnson@example.com",
            first_name="Emily",
            last_name="Johnson",
            password=self.VALID_PASSWORD,
        )

        response = self.client.post(
            self.LOGIN_URL,
            {"email": "EMILY.JOHNSON@example.com", "password": self.VALID_PASSWORD},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data,
            {
                "id": user.id,
                "email": "emily.johnson@example.com",
                "first_name": "Emily",
                "last_name": "Johnson",
            },
        )
        self.assertIn(ACCESS_TOKEN_HEADER, response.headers)
        self.assertIn(REFRESH_TOKEN_HEADER, response.headers)
        self.assertNotIn("access", response.data)
        self.assertNotIn("refresh", response.data)

        # Returned access token authorizes /users/me
        me_response = self.client.get(
            self.ME_URL,
            HTTP_AUTHORIZATION=f"Bearer {response.headers[ACCESS_TOKEN_HEADER]}",
        )
        self.assertEqual(me_response.status_code, status.HTTP_200_OK)
        self.assertEqual(me_response.data["id"], user.id)

    def test_login_invalid_credentials_and_inactive_user_return_same_400(self) -> None:
        User.objects.create_user(
            email="active@example.com",
            first_name="Active",
            last_name="User",
            password=self.VALID_PASSWORD,
            is_active=True,
        )
        User.objects.create_user(
            email="inactive@example.com",
            first_name="Inactive",
            last_name="User",
            password=self.VALID_PASSWORD,
            is_active=False,
        )

        wrong_email = self.client.post(
            self.LOGIN_URL,
            {"email": "missing@example.com", "password": self.VALID_PASSWORD},
            format="json",
        )
        wrong_password = self.client.post(
            self.LOGIN_URL,
            {"email": "active@example.com", "password": "WrongPassword123!"},
            format="json",
        )
        inactive_user = self.client.post(
            self.LOGIN_URL,
            {"email": "inactive@example.com", "password": self.VALID_PASSWORD},
            format="json",
        )

        for res in (wrong_email, wrong_password, inactive_user):
            self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertEqual(
                res.data,
                {"non_field_errors": ["Invalid email or password."]},
            )

    def test_token_refresh_returns_access_token_in_header_only(self) -> None:
        User.objects.create_user(
            email="emily@example.com",
            first_name="Emily",
            last_name="Johnson",
            password=self.VALID_PASSWORD,
        )
        login_res = self.client.post(
            self.LOGIN_URL,
            {"email": "emily@example.com", "password": self.VALID_PASSWORD},
            format="json",
        )
        refresh_token = login_res.headers[REFRESH_TOKEN_HEADER]

        refresh_res = self.client.post(
            self.TOKEN_REFRESH_URL,
            {"refresh": refresh_token},
            format="json",
        )

        self.assertEqual(refresh_res.status_code, status.HTTP_200_OK)
        self.assertIn(ACCESS_TOKEN_HEADER, refresh_res.headers)
        self.assertNotIn("access", refresh_res.data)
        self.assertNotIn("refresh", refresh_res.data)
        self.assertEqual(refresh_res.data, {})

        # New access token works on protected endpoint
        me_response = self.client.get(
            self.ME_URL,
            HTTP_AUTHORIZATION=f"Bearer {refresh_res.headers[ACCESS_TOKEN_HEADER]}",
        )
        self.assertEqual(me_response.status_code, status.HTTP_200_OK)

    def test_token_refresh_invalid_token_returns_401(self) -> None:
        response = self.client.post(
            self.TOKEN_REFRESH_URL,
            {"refresh": "invalid.token.value"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertNotIn(ACCESS_TOKEN_HEADER, response.headers)

    def test_me_requires_authentication(self) -> None:
        get_res = self.client.get(self.ME_URL)
        patch_res = self.client.patch(
            self.ME_URL,
            {"first_name": "Updated"},
            format="json",
        )
        self.assertEqual(get_res.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(patch_res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_me_get_returns_profile(self) -> None:
        user = User.objects.create_user(
            email="emily@example.com",
            first_name="Emily",
            last_name="Johnson",
            password=self.VALID_PASSWORD,
        )
        self.client.force_authenticate(user=user)

        response = self.client.get(self.ME_URL)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data,
            {
                "id": user.id,
                "email": "emily@example.com",
                "first_name": "Emily",
                "last_name": "Johnson",
            },
        )

    def test_me_patch_updates_names_only_and_ignores_email(self) -> None:
        user = User.objects.create_user(
            email="emily@example.com",
            first_name="Emily",
            last_name="Johnson",
            password=self.VALID_PASSWORD,
        )
        self.client.force_authenticate(user=user)

        response = self.client.patch(
            self.ME_URL,
            {
                "email": "new.email@example.com",
                "first_name": "Emma",
                "last_name": "Smith",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data,
            {
                "id": user.id,
                "email": "emily@example.com",
                "first_name": "Emma",
                "last_name": "Smith",
            },
        )
        user.refresh_from_db()
        self.assertEqual(user.email, "emily@example.com")
        self.assertEqual(user.first_name, "Emma")
        self.assertEqual(user.last_name, "Smith")
