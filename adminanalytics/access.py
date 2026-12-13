from functools import wraps
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

REPORT_PERMISSIONS = (
    'accounts.view_user', 'bookings.view_booking', 'payments.view_payment',
    'garages.view_garage', 'services.view_service', 'reviews.view_review',
    'support.view_dispute',
)

def is_admin(user):
    return (user.is_authenticated and user.is_active and user.is_staff
            and user.role == 'admin')

def admin_required(*permissions):
    def decorator(view):
        @login_required
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            if not is_admin(request.user) or not request.user.has_perms(permissions):
                raise PermissionDenied
            return view(request, *args, **kwargs)
        return wrapped
    return decorator
