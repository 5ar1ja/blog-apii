from typing import Any

from django.contrib.auth.password_validation import validate_password
from rest_framework.serializers import (
    CharField,
    EmailField,
    ModelSerializer,
    Serializer,
    ValidationError,
)

from apps.auths.models import EMAIL_MAX_LENGTH, PASSWORD_MAX_LENGTH, User


class UserProfileSerializer(ModelSerializer):
    """Serializer for reading and updating the authenticated user's profile."""

    class Meta:
        model = User
        fields = ["id", "email", "first_name", "last_name"]
        read_only_fields = ["id", "email"]


class UserRegisterSerializer(ModelSerializer):
    """Serializer for user registration."""

    class Meta:
        model = User
        fields = ["id", "email", "first_name", "last_name", "password"]
        read_only_fields = ["id"]
        extra_kwargs = {
            # Skip DRF's default UniqueValidator so uniqueness is checked after .lower().
            "email": {"validators": []},
            "password": {
                "write_only": True,
                "max_length": PASSWORD_MAX_LENGTH,
            },
        }

    def validate_email(self, value: str) -> str:
        email = value.lower()
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError("A user with this email already exists.")
        return email

    def validate_password(self, value: str) -> str:
        validate_password(value)
        return value

    def create(self, validated_data: dict[str, Any]) -> User:
        return User.objects.create_user(**validated_data)


class UserLoginSerializer(Serializer):
    """Serializer for user authentication."""

    email = EmailField(required=True, max_length=EMAIL_MAX_LENGTH)
    password = CharField(
        required=True,
        write_only=True,
        max_length=PASSWORD_MAX_LENGTH,
    )

    def validate_email(self, value: str) -> str:
        return value.lower()

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        email: str = attrs["email"]
        password: str = attrs["password"]

        user = User.objects.filter(email__iexact=email).first()
        if not user or not user.is_active or not user.check_password(password):
            raise ValidationError("Invalid email or password.")

        attrs["user"] = user
        return attrs
