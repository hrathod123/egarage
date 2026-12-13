from django.utils.cache import add_never_cache_headers


class PrivateResponseMiddleware:
    """Prevent shared caching of session-bound pages and auth/payment responses."""
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        user = getattr(request, 'user', None)
        private_path = request.path_info.startswith((
            '/accounts/', '/admin/', '/dashboard/', '/payments/', '/bookings/',
            '/communications/', '/notifications/', '/support/', '/vehicles/',
        ))
        if private_path or (user is not None and user.is_authenticated):
            add_never_cache_headers(response)
        return response
