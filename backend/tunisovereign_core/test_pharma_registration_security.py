from django.test import TestCase, override_settings

from rest_framework.test import APIClient

from rest_framework_simplejwt.tokens import (
    RefreshToken,
)

from tunisovereign_core.models import StakeholderUser


@override_settings(
    ALLOWED_HOSTS=["testserver", "localhost"]
)
class TestPharmaRegistrationSecurity(TestCase):

    def test_registration_cannot_grant_privileged_roles(self):

        for role in (
            "NATIONAL_ADMIN",
            "REGIONAL_AUDITOR",
            "AGENT_SERVICE",
        ):

            with self.subTest(role=role):

                username = f"security_{role.lower()}"

                response = APIClient().post(
                    "/api/auth/register/",
                    {
                        "username": username,
                        "password": "Synthetic-Test!9827",
                        "email": f"{username}@example.com",
                        "role": role,
                        "governorate": "Tunis",
                    },
                    format="json",
                )

                self.assertEqual(
                    response.status_code,
                    201,
                    response.content,
                )

                user = StakeholderUser.objects.get(
                    username=username
                )

                self.assertEqual(
                    user.role,
                    "PHARMACIST",
                )

                self.assertFalse(user.is_superuser)
                self.assertFalse(user.is_staff)

                client = APIClient()

                token = RefreshToken.for_user(
                    user
                ).access_token

                client.credentials(
                    HTTP_AUTHORIZATION=f"Bearer {token}"
                )

                denied = client.get(
                    "/api/v1/anchor-requests/"
                )

                self.assertEqual(
                    denied.status_code,
                    403,
                )

        print(
            "[PASS] Public registration cannot grant privileged roles"
        )
