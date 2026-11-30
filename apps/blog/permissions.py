from typing import Any

from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.request import Request as DRFRequest

from apps.blog.models import Post


class IsPostAuthorOrStaffForDelete(BasePermission):
    """Allow post edits only to the author, and deletion to the author or staff."""

    message = "You do not have permission to perform this action on this post."

    def has_object_permission(
        self, request: DRFRequest, view: Any, obj: Post
    ) -> bool:
        if request.method in SAFE_METHODS:
            return True
        if request.method == "DELETE":
            return bool(
                request.user
                and request.user.is_authenticated
                and (obj.author_id == request.user.id or request.user.is_staff)
            )
        return bool(
            request.user
            and request.user.is_authenticated
            and obj.author_id == request.user.id
        )
