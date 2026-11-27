from datetime import timedelta
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.utils import timezone
from rest_framework import generics, permissions, status, decorators
from rest_framework.response import Response
from rest_framework.views import APIView
from drf_spectacular.utils import extend_schema


from .models import PasswordResetOTP
from .serializers import (
    UserRegistrationSerializer,
    ChangePasswordSerializer,
    ForgotPasswordRequestSerializer,
    ResetPasswordConfirmSerializer,
)

User = get_user_model()

@extend_schema(
        tags=['Authentication'],
        summary='Create an Account',
        auth=[],
        request=UserRegistrationSerializer,
        responses={201: UserRegistrationSerializer}
    )
class RegisterView(generics.CreateAPIView):
    serializer_class = UserRegistrationSerializer
    permission_classes = [permissions.AllowAny]



class ChangePasswordView(APIView):
    """POST /api/v1/auth/password/change/ -> Authenticated user changes their password."""
    permission_classes = [permissions.IsAuthenticated]
    # The Swagger documentation

    @extend_schema(
        tags=["Authentication"],
        summary="Change password (Authenticated)",
        request=ChangePasswordSerializer,
        responses={200: {"type": "object", "properties": {"message": {"type": "string"}}}},
    )
    def post(self, request, *args, **kwargs):
        serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)

        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save(update_fields=["password"])
        return Response({"message": "Password changed successfully."}, status=status.HTTP_200_OK)


class ForgotPasswordView(APIView):
    """POST /api/v1/auth/password/forgot/ -> Sends a 6-digit OTP to the user's email."""
    permission_classes = [permissions.AllowAny]

    # The Forgot password documentation

    @extend_schema(
        tags=["Authentication"],
        summary="Request password reset OTP",
        request=ForgotPasswordRequestSerializer,
        responses={200: {"type": "object", "properties": {"message": {"type": "string"}}}},
    )

    # The post request
    def post(self, request, *args, **kwargs):
        serializer = ForgotPasswordRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data["email"].lower().strip()
        user = User.objects.filter(email__iexact=email).first()

        if user:
            # Rate limit: block duplicate OTP requests within 60 seconds
            recent_otp = PasswordResetOTP.objects.filter(
                user=user,
                is_used=False,
                created_at__gte=timezone.now() - timedelta(minutes=1),
            ).first()
            if recent_otp:
                return Response(
                    {"error": "Please wait 1 minute before requesting another OTP."},
                    status=status.HTTP_429_TOO_MANY_REQUESTS,
                )

            # Invalidate any older unused OTPs
            PasswordResetOTP.objects.filter(user=user, is_used=False).update(is_used=True)

            code = PasswordResetOTP.generate_code()
            PasswordResetOTP.objects.create(user=user, code=code)

            send_mail(
                subject="Password Reset OTP",
                message=f"Your password reset code is {code}. It expires in 10 minutes.",
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[user.email],
                fail_silently=False,
            )

        # Return a generic 200 message so attackers cannot enumerate registered emails
        return Response(
            {"message": "If an account exists with this email, a password reset OTP has been sent."},
            status=status.HTTP_200_OK,
        )


class ResetPasswordConfirmView(APIView):
    """POST /api/v1/auth/password/reset/ -> Verifies OTP and sets a new password."""
    permission_classes = [permissions.AllowAny]

    # the swagger documentation
    @extend_schema(
        tags=["Authentication"],
        summary="Confirm password reset with OTP",
        request=ResetPasswordConfirmSerializer,
        responses={200: {"type": "object", "properties": {"message": {"type": "string"}}}},
    )

    def post(self, request, *args, **kwargs):
        serializer = ResetPasswordConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data["email"].lower().strip()
        code = serializer.validated_data["code"]
        new_password = serializer.validated_data["new_password"]

        user = User.objects.filter(email__iexact=email).first()
        if not user:
            return Response({"error": "Invalid email or OTP code."}, status=status.HTTP_400_BAD_REQUEST)

        otp = PasswordResetOTP.objects.filter(user=user, code=code, is_used=False).first()
        if not otp or otp.is_expired:
            return Response({"error": "Invalid or expired OTP code."}, status=status.HTTP_400_BAD_REQUEST)

        otp.is_used = True
        otp.save(update_fields=["is_used"])

        user.set_password(new_password)
        user.save(update_fields=["password"])

        return Response({"message": "Password has been reset successfully."}, status=status.HTTP_200_OK)