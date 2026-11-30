from typing import Any

from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request as DRFRequest
from rest_framework.response import Response as DRFResponse
from rest_framework.status import HTTP_200_OK, HTTP_201_CREATED
from rest_framework.viewsets import ViewSet
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView

from apps.auths.models import User
from apps.auths.serializers import (
    UserLoginSerializer,
    UserProfileSerializer,
    UserRegisterSerializer,
)

ACCESS_TOKEN_HEADER = "X-Access-Token"
REFRESH_TOKEN_HEADER = "X-Refresh-Token"


class UserViewSet(ViewSet):
    """ViewSet for user registration, login, and profile management."""

    queryset = User.objects.all()
    permission_classes = [IsAuthenticated]  # noqa: RUF012

    @action(
        methods=["post"],
        detail=False,
        url_path="register",
        url_name="register",
        permission_classes=[AllowAny],
    )
    def register(self, request: DRFRequest) -> DRFResponse:
        """Create a new user account."""
        serializer = UserRegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return DRFResponse(serializer.data, status=HTTP_201_CREATED)

    @action(
        methods=["post"],
        detail=False,
        url_path="login",
        url_name="login",
        permission_classes=[AllowAny],
    )
    def login(self, request: DRFRequest) -> DRFResponse:
        """Authenticate a user and return tokens in response headers."""
        serializer = UserLoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user: User = serializer.validated_data["user"]

        refresh_token = RefreshToken.for_user(user)
        headers = {
            ACCESS_TOKEN_HEADER: str(refresh_token.access_token),
            REFRESH_TOKEN_HEADER: str(refresh_token),
        }
        return DRFResponse(
            UserProfileSerializer(user).data,
            status=HTTP_200_OK,
            headers=headers,
        )

    @action(
        methods=["get", "patch"],
        detail=False,
        url_path="me",
        url_name="me",
        permission_classes=[IsAuthenticated],
    )
    def me(self, request: DRFRequest) -> DRFResponse:
        """Retrieve or partially update the authenticated user's profile."""
        if request.method == "GET":
            serializer = UserProfileSerializer(request.user)
            return DRFResponse(serializer.data, status=HTTP_200_OK)

        serializer = UserProfileSerializer(
            request.user,
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return DRFResponse(serializer.data, status=HTTP_200_OK)


class CustomTokenRefreshView(TokenRefreshView):
    """Refresh access token and place it in the X-Access-Token header."""

    def post(self, request: DRFRequest, *args: Any, **kwargs: Any) -> DRFResponse:
        response = super().post(request, *args, **kwargs)
        access_token = response.data.pop("access", None)
        if access_token is not None:
            response[ACCESS_TOKEN_HEADER] = access_token
        return response