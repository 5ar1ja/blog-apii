from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.blog.views import CategoryViewSet, PostViewSet, TagViewSet

router = DefaultRouter(trailing_slash=False)
router.register("categories", CategoryViewSet, basename="categories")
router.register("tags", TagViewSet, basename="tags")
router.register("posts", PostViewSet, basename="posts")

urlpatterns = [
    path("", include(router.urls)),
]
