from datetime import timedelta
from django.contrib.auth import get_user_model
from django.core import mail
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase
from django.test import override_settings

from .models import PasswordResetOTP

User = get_user_model()

@override_settings(PAYSTACK_SECRET_KEY="sk_test_dummy_12345")
class UserAuthAndPasswordTests(APITestCase):
    def setUp(self):
        self.register_url = reverse("auth-register")
        self.login_url = reverse("auth-login")
        self.change_pw_url = reverse("auth-password-change")
        self.forgot_pw_url = reverse("auth-password-forgot")
        self.reset_pw_url = reverse("auth-password-reset")

        self.user_data = {
            "phone_number": "08011112222",
            "email": "tester@example.com",
            "first_name": "Khadija",
            "last_name": "Ismail",
            "password": "StrongPassword123!",
        }

    def test_register_creates_user_and_wallet(self):
        res = self.client.post(self.register_url, self.user_data, format="json")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        user = User.objects.get(phone_number="08011112222")
        self.assertTrue(hasattr(user, "wallet"))
        self.assertEqual(str(user.wallet.balance), "0.00")

    def test_login_returns_jwt_tokens(self):
        User.objects.create_user(**self.user_data)
        res = self.client.post(
            self.login_url,
            {"phone_number": "08011112222", "password": "StrongPassword123!"},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn("access", res.data)
        self.assertIn("refresh", res.data)

    def test_authenticated_change_password(self):
        user = User.objects.create_user(**self.user_data)
        self.client.force_authenticate(user=user)

        # Wrong old password should fail
        bad_res = self.client.post(
            self.change_pw_url,
            {"old_password": "WrongPassword!", "new_password": "NewPassword456!"},
            format="json",
        )
        self.assertEqual(bad_res.status_code, status.HTTP_400_BAD_REQUEST)

        # Correct old password succeeds
        good_res = self.client.post(
            self.change_pw_url,
            {"old_password": "StrongPassword123!", "new_password": "NewPassword456!"},
            format="json",
        )
        self.assertEqual(good_res.status_code, status.HTTP_200_OK)
        user.refresh_from_db()
        self.assertTrue(user.check_password("NewPassword456!"))

    def test_forgot_and_reset_password_otp_flow(self):
        user = User.objects.create_user(**self.user_data)

        # 1. Request OTP
        res = self.client.post(self.forgot_pw_url, {"email": "tester@example.com"}, format="json")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 1)

        otp = PasswordResetOTP.objects.get(user=user)

        # 2. Rate-limit blocks immediate second OTP request within 1 minute
        rate_res = self.client.post(self.forgot_pw_url, {"email": "tester@example.com"}, format="json")
        self.assertEqual(rate_res.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

        # 3. Confirm password reset with valid OTP
        reset_res = self.client.post(
            self.reset_pw_url,
            {"email": "tester@example.com", "code": otp.code, "new_password": "ResetPassword789!"},
            format="json",
        )
        self.assertEqual(reset_res.status_code, status.HTTP_200_OK)
        user.refresh_from_db()
        self.assertTrue(user.check_password("ResetPassword789!"))

        # 4. Reusing the same OTP fails
        reuse_res = self.client.post(
            self.reset_pw_url,
            {"email": "tester@example.com", "code": otp.code, "new_password": "AnotherPassword999!"},
            format="json",
        )
        self.assertEqual(reuse_res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_expired_otp_is_rejected(self):
        user = User.objects.create_user(**self.user_data)
        otp = PasswordResetOTP.objects.create(user=user, code="123456")
        # Backdate created_at by 11 minutes
        PasswordResetOTP.objects.filter(id=otp.id).update(created_at=timezone.now() - timedelta(minutes=11))

        res = self.client.post(
            self.reset_pw_url,
            {"email": "tester@example.com", "code": "123456", "new_password": "ResetPassword789!"},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)