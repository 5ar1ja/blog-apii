from django.contrib.auth import get_user_model
from rest_framework.serializers import IntegerField, ModelSerializer

from apps.blog.models import Category, Comment, Post, Tag

User = get_user_model()


class CategorySerializer(ModelSerializer):
    """Serializer for blog categories."""

    class Meta:
        model = Category
        fields = ["id", "name", "slug"]


class TagSerializer(ModelSerializer):
    """Serializer for blog tags."""

    class Meta:
        model = Tag
        fields = ["id", "name", "slug"]


class PostAuthorSerializer(ModelSerializer):
    """Nested serializer for post and comment authors."""

    class Meta:
        model = User
        fields = ["id", "first_name", "last_name"]


class PostListSerializer(ModelSerializer):
    """Serializer for listing posts with nested relations and comment count."""

    author = PostAuthorSerializer(read_only=True)
    category = CategorySerializer(read_only=True)
    tags = TagSerializer(many=True, read_only=True)
    comments_count = IntegerField(read_only=True)

    class Meta:
        model = Post
        fields = [
            "id",
            "title",
            "slug",
            "author",
            "category",
            "tags",
            "comments_count",
            "created_at",
        ]


class PostDetailSerializer(PostListSerializer):
    """Serializer for a single post including body and update timestamp."""

    class Meta(PostListSerializer.Meta):
        fields = PostListSerializer.Meta.fields + ["body", "updated_at"]


class PostWriteSerializer(ModelSerializer):
    """Serializer for creating and updating posts by category/tag IDs."""

    class Meta:
        model = Post
        fields = ["title", "body", "category", "tags", "status"]


class CommentSerializer(ModelSerializer):
    """Serializer for reading comments with nested author info."""

    author = PostAuthorSerializer(read_only=True)

    class Meta:
        model = Comment
        fields = ["id", "author", "body", "created_at"]


class CommentCreateSerializer(ModelSerializer):
    """Serializer for creating a comment on a published post."""

    class Meta:
        model = Comment
        fields = ["body"]
