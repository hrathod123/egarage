from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

from .models import User


def role_required(*allowed_roles):

    def decorator(view_func):

        @login_required
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):

            user = request.user

            if not user.is_active:
                raise PermissionDenied

            if user.role not in allowed_roles:
                raise PermissionDenied

            if (
                user.role == User.Role.ADMIN
                and not user.is_staff
            ):
                raise PermissionDenied

            return view_func(
                request,
                *args,
                **kwargs
            )

        return wrapper

    return decorator