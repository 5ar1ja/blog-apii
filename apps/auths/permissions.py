from typing import Any

from rest_framework.permissions import BasePermission
from rest_framework.request import Request as DRFRequest

from apps.auths.models import User

class IsOwner(BasePermission):
    """
    разрешения только для пользователей которые указывают на себя же
    """

    message = "Permission denied! You don't own this account."

    def has_object_permission(self, request: DRFRequest, view: Any, obj: User) -> bool:
        """returns True if user is me"""

        user: User = request.user
        return bool(
            user and
            user.is_authenticated and 
            obj.id == user.id
        )


# думаю тут оно не нужно так как у нас блог апи
# class IsOwnerOrAdmin(BasePermission):
#     """
#     разрешения только для пользователей которые указывают на себя же
#     """

#     message = "Permission denied! You don't own this account."

#     def has_object_permission(self, request: DRFRequest, view: Any, obj: User) -> bool:
#         """returns True if user is me"""

#         user: User = request.user
#         return bool(
#             user and
#             user.is_authenticated and 
#             obj.id == user.id or user.is_staff
#         )
