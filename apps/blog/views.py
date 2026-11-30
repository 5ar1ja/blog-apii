from typing import Any

from django.core.cache import cache
from django.db.models import Count, Q, QuerySet
from django.http import Http404
from django.utils.text import slugify
from rest_framework.decorators import action
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, BasePermission, IsAuthenticated
from rest_framework.request import Request as DRFRequest
from rest_framework.response import Response as DRFResponse
from rest_framework.status import (
    HTTP_200_OK,
    HTTP_201_CREATED,
    HTTP_204_NO_CONTENT,
)
from rest_framework.viewsets import ViewSet

from apps.blog.models import Category, Post, Tag
from apps.blog.permissions import IsPostAuthorOrStaffForDelete
from apps.blog.serializers import (
    CategorySerializer,
    CommentCreateSerializer,
    CommentSerializer,
    PostDetailSerializer,
    PostListSerializer,
    PostWriteSerializer,
    TagSerializer,
)

POSTS_PAGE_SIZE = 10
CATEGORY_CACHE_KEY = "categories"
TAG_CACHE_KEY = "tags"
TAXONOMY_CACHE_TIMEOUT = 10 * 60


class PostPagination(PageNumberPagination):
    """Pagination configuration for the posts list endpoint."""

    page_size = POSTS_PAGE_SIZE


class CategoryViewSet(ViewSet):
    """Read-only ViewSet listing all categories alphabetically."""

    queryset = Category.objects.all()
    permission_classes = [AllowAny]

    def list(self, request: DRFRequest) -> DRFResponse:
        cached_categories = cache.get(CATEGORY_CACHE_KEY)
        if cached_categories is not None:
            return DRFResponse(cached_categories, status=HTTP_200_OK)
        categories = self.queryset.order_by("name")
        serializer = CategorySerializer(categories, many=True)
        cache.set(CATEGORY_CACHE_KEY, serializer.data, TAXONOMY_CACHE_TIMEOUT)
        return DRFResponse(serializer.data, status=HTTP_200_OK)


class TagViewSet(ViewSet):
    """Read-only ViewSet listing all tags alphabetically."""

    queryset = Tag.objects.all()
    permission_classes = [AllowAny]

    def list(self, request: DRFRequest) -> DRFResponse:
        cached_tags = cache.get(TAG_CACHE_KEY)
        if cached_tags is not None:
            return DRFResponse(cached_tags, status=HTTP_200_OK)
        tags = self.queryset.order_by("name")
        serializer = TagSerializer(tags, many=True)
        cache.set(TAG_CACHE_KEY, serializer.data, TAXONOMY_CACHE_TIMEOUT)
        return DRFResponse(serializer.data, status=HTTP_200_OK)


class PostViewSet(ViewSet):
    """ViewSet for reading, creating, updating, deleting posts and comments."""

    queryset = Post.objects.all()

    def get_permissions(self) -> list[BasePermission]:
        if self.action in ("list", "retrieve"):
            return [AllowAny()]
        if self.action == "create":
            return [IsAuthenticated()]
        if self.action in ("partial_update", "destroy"):
            return [IsAuthenticated(), IsPostAuthorOrStaffForDelete()]
        if self.action == "comments":
            if self.request.method == "GET":
                return [AllowAny()]
            return [IsAuthenticated()]
        return [IsAuthenticated()]

    def _base_queryset(self) -> QuerySet[Post]:
        return (
            Post.objects.select_related("author", "category")
            .prefetch_related("tags")
            .annotate(comments_count=Count("comments"))
        )

    def _get_post_or_404(
        self,
        request: DRFRequest,
        pk: Any,
        *,
        published_only: bool = False,
        queryset: QuerySet[Post] | None = None,
    ) -> Post:
        qs = queryset if queryset is not None else self._base_queryset()
        if not published_only and request.user.is_authenticated:
            qs = qs.filter(Q(status=Post.Status.PUBLISHED) | Q(author=request.user))
        else:
            qs = qs.filter(status=Post.Status.PUBLISHED)

        try:
            return qs.get(pk=pk)
        except (Post.DoesNotExist, ValueError) as exc:
            raise Http404("No Post matches the given query.") from exc

    def _generate_unique_slug(self, title: str) -> str:
        max_length = Post._meta.get_field("slug").max_length
        base_slug = (slugify(title) or "post")[:max_length]
        slug = base_slug
        suffix = 2
        while Post.objects.filter(slug=slug).exists():
            suffix_str = f"-{suffix}"
            slug = f"{base_slug[: max_length - len(suffix_str)]}{suffix_str}"
            suffix += 1
        return slug

    def list(self, request: DRFRequest) -> DRFResponse:
        """List published posts newest first, optionally filtered by category slug."""
        qs = (
            self._base_queryset()
            .filter(status=Post.Status.PUBLISHED)
            .order_by("-created_at", "-id")
        )
        category_slug = request.query_params.get("category")
        if category_slug:
            qs = qs.filter(category__slug=category_slug)

        paginator = PostPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        serializer = PostListSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    def create(self, request: DRFRequest) -> DRFResponse:
        """Create a post authored by the authenticated user."""
        serializer = PostWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        slug = self._generate_unique_slug(serializer.validated_data["title"])
        post = serializer.save(author=request.user, slug=slug)
        post = self._base_queryset().get(pk=post.pk)
        return DRFResponse(PostDetailSerializer(post).data, status=HTTP_201_CREATED)

    def retrieve(self, request: DRFRequest, pk: Any = None) -> DRFResponse:
        """Retrieve a published post or the authenticated author's draft."""
        post = self._get_post_or_404(request, pk)
        return DRFResponse(PostDetailSerializer(post).data, status=HTTP_200_OK)

    def partial_update(self, request: DRFRequest, pk: Any = None) -> DRFResponse:
        """Partially update a post (author only; slug stays unchanged)."""
        post = self._get_post_or_404(request, pk)
        self.check_object_permissions(request, post)

        serializer = PostWriteSerializer(post, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        post = self._base_queryset().get(pk=post.pk)
        return DRFResponse(PostDetailSerializer(post).data, status=HTTP_200_OK)

    def destroy(self, request: DRFRequest, pk: Any = None) -> DRFResponse:
        """Delete a post (author or staff)."""
        post = self._get_post_or_404(request, pk)
        self.check_object_permissions(request, post)
        post.delete()
        return DRFResponse(status=HTTP_204_NO_CONTENT)

    @action(
        methods=["get", "post"],
        detail=True,
        url_path="comments",
        url_name="comments",
    )
    def comments(self, request: DRFRequest, pk: Any = None) -> DRFResponse:
        """List or add comments on a published post."""
        post = self._get_post_or_404(
            request, pk, published_only=True, queryset=Post.objects.all()
        )

        if request.method == "GET":
            comments = post.comments.select_related("author").order_by(
                "created_at", "id"
            )
            serializer = CommentSerializer(comments, many=True)
            return DRFResponse(serializer.data, status=HTTP_200_OK)

        serializer = CommentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        comment = serializer.save(post=post, author=request.user)
        from apps.blog.tasks import send_new_comment_email

        send_new_comment_email.delay(comment.id)
        return DRFResponse(CommentSerializer(comment).data, status=HTTP_201_CREATED)
