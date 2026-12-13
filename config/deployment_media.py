"""Serve known garage/service raster images after checking record visibility.

All other media are denied by default. No arbitrary media directory listing.
"""
from pathlib import Path, PurePosixPath
from PIL import Image
from django.conf import settings
from django.http import FileResponse, Http404
from django.views.decorators.http import require_safe
from bookings.models import Booking
from garages.models import Garage
from services.models import Service

MIME = {
    '.jpg': ('JPEG', 'image/jpeg'), '.jpeg': ('JPEG', 'image/jpeg'),
    '.png': ('PNG', 'image/png'), '.webp': ('WEBP', 'image/webp'),
    '.gif': ('GIF', 'image/gif'), '.avif': ('AVIF', 'image/avif'),
}
MAX_BYTES = 12 * 1024 * 1024
MAX_PIXELS = 30_000_000


def image_allowed(user, name):
    garages = Garage.objects.filter(image=name)
    services = Service.objects.filter(image=name)
    if garages.filter(is_active=True, is_approved=True, provider__is_active=True).exists():
        return True
    if services.filter(is_active=True, category__is_active=True, garage__is_active=True,
                       garage__is_approved=True, garage__provider__is_active=True).exists():
        return True
    if not user.is_authenticated or not user.is_active:
        return False
    if user.role == 'admin' and user.is_staff:
        return ((user.has_perm('garages.view_garage') and garages.exists()) or
                (user.has_perm('services.view_service') and services.exists()))
    if user.role == 'service_provider':
        return (garages.filter(provider=user).exists() or services.filter(garage__provider=user).exists())
    if user.role == 'customer':
        return Booking.objects.filter(customer=user).filter(service__in=services).exists() or \
            Booking.objects.filter(customer=user, service__garage__in=garages).exists()
    return False


@require_safe
def media_image(request, name):
    relative = PurePosixPath(name)
    if ('\\' in name or '\x00' in name or relative.is_absolute() or '..' in relative.parts or
            relative.as_posix() != name or relative.suffix.lower() not in MIME):
        raise Http404
    if not image_allowed(request.user, name):
        raise Http404
    root = Path(settings.MEDIA_ROOT).resolve()
    file_path = root.joinpath(*relative.parts)
    try:
        resolved = file_path.resolve(strict=True)
        if not resolved.is_relative_to(root) or resolved != file_path or not resolved.is_file():
            raise Http404
        if resolved.stat().st_size > MAX_BYTES:
            raise Http404
        expected_format, mime = MIME[relative.suffix.lower()]
        # Reject mismatched format and oversized dimensions; this is not a substitute
        # for upload-time validation, re-encoding and malware checks.
        with Image.open(resolved) as image:
            if image.format != expected_format or image.width * image.height > MAX_PIXELS:
                raise Http404
            image.verify()
        stream = resolved.open('rb')
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        raise Http404
    response = FileResponse(stream, content_type=mime)
    response['Cache-Control'] = 'private, no-store'
    response['X-Content-Type-Options'] = 'nosniff'
    response['Content-Security-Policy'] = "default-src 'none'; sandbox"
    return response
