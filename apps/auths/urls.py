from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.auths.views import CustomTokenRefreshView, UserViewSet

router = DefaultRouter(trailing_slash=False)
router.register("users", UserViewSet, basename="users")

urlpatterns = [
    path("", include(router.urls)),
    path("token/refresh", CustomTokenRefreshView.as_view(), name="token-refresh"),
]
