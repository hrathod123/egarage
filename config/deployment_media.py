
"""Secure media serving for local and Supabase storage."""

from io import BytesIO
from pathlib import Path, PurePosixPath

from PIL import Image
from botocore.exceptions import ClientError

from django.conf import settings
from django.core.files.storage import default_storage
from django.http import HttpResponse, Http404
from django.views.decorators.http import require_safe

from bookings.models import Booking
from garages.models import Garage
from services.models import Service, ServiceCategory


MIME = {
    ".jpg": ("JPEG", "image/jpeg"),
    ".jpeg": ("JPEG", "image/jpeg"),
    ".png": ("PNG", "image/png"),
    ".webp": ("WEBP", "image/webp"),
    ".gif": ("GIF", "image/gif"),
    ".avif": ("AVIF", "image/avif"),
}

MAX_BYTES = 12 * 1024 * 1024
CLOUD_MAX_BYTES = 4 * 1024 * 1024
MAX_PIXELS = 30_000_000


def image_allowed(user, name):

    categories = ServiceCategory.objects.filter(image=name)
    garages = Garage.objects.filter(image=name)
    services = Service.objects.filter(image=name)

    if categories.filter(is_active=True).exists():
        return True

    if garages.filter(
        is_active=True,
        is_approved=True,
        provider__is_active=True
    ).exists():
        return True

    if services.filter(
        is_active=True,
        category__is_active=True,
        garage__is_active=True,
        garage__is_approved=True,
        garage__provider__is_active=True
    ).exists():
        return True

    if not user.is_authenticated or not user.is_active:
        return False

    if user.role == "admin" and user.is_staff:
        return (
            (
                user.has_perm("services.view_servicecategory")
                and categories.exists()
            )
            or (
                user.has_perm("garages.view_garage")
                and garages.exists()
            )
            or (
                user.has_perm("services.view_service")
                and services.exists()
            )
        )

    if user.role == "service_provider":
        return (
            garages.filter(provider=user).exists()
            or services.filter(
                garage__provider=user
            ).exists()
        )

    if user.role == "customer":
        return (
            Booking.objects.filter(
                customer=user,
                service__in=services
            ).exists()
            or Booking.objects.filter(
                customer=user,
                service__garage__in=garages
            ).exists()
        )

    return False


@require_safe
def media_image(request, name):

    relative = PurePosixPath(name)

    if (
        "\\" in name
        or "\x00" in name
        or relative.is_absolute()
        or ".." in relative.parts
        or relative.as_posix() != name
        or relative.suffix.lower() not in MIME
    ):
        raise Http404

    if not image_allowed(request.user, name):
        raise Http404

    expected_format, mime = MIME[
        relative.suffix.lower()
    ]

    use_cloud = getattr(
        settings,
        "USE_SUPABASE_STORAGE",
        False
    )

    try:

        if use_cloud:

            if default_storage.size(name) > CLOUD_MAX_BYTES:
                raise Http404

            with default_storage.open(name, "rb") as stream:
                data = stream.read(CLOUD_MAX_BYTES + 1)

            if len(data) > CLOUD_MAX_BYTES:
                raise Http404

        else:

            root = Path(settings.MEDIA_ROOT).resolve()

            file_path = root.joinpath(*relative.parts)
            resolved = file_path.resolve(strict=True)

            if (
                not resolved.is_relative_to(root)
                or resolved != file_path
                or not resolved.is_file()
            ):
                raise Http404

            if resolved.stat().st_size > MAX_BYTES:
                raise Http404

            with resolved.open("rb") as stream:
                data = stream.read(MAX_BYTES + 1)

            if len(data) > MAX_BYTES:
                raise Http404

        with Image.open(BytesIO(data)) as image:

            if image.format != expected_format:
                raise Http404

            if image.width * image.height > MAX_PIXELS:
                raise Http404

            image.verify()

    except ClientError as error:

        code = str(
            error.response.get("Error", {}).get("Code", "")
        )

        if code in ("404", "NoSuchKey", "NotFound"):
            raise Http404 from error

        raise

    except (
        OSError,
        ValueError,
        SyntaxError,
        Image.DecompressionBombError
    ) as error:
        raise Http404 from error

    response = HttpResponse(
        data,
        content_type=mime
    )

    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = (
        "default-src 'none'; sandbox"
    )

    return response

# Temporary production media diagnostics

import logging
import traceback
from functools import wraps

_media_logger = logging.getLogger("django.request")
_original_media_image = media_image


@wraps(_original_media_image)
def media_image(request, name):

    _media_logger.warning(
        "MEDIA_DIAG settings=%s cloud=%s storage=%s",
        settings.SETTINGS_MODULE,
        getattr(settings, "USE_SUPABASE_STORAGE", False),
        default_storage.__class__.__name__,
    )

    try:
        response = _original_media_image(request, name)

        _media_logger.warning(
            "MEDIA_DIAG response=%s",
            response.status_code,
        )

        return response

    except Http404 as error:

        frame = traceback.extract_tb(
            error.__traceback__
        )[-1]

        _media_logger.warning(
            "MEDIA_DIAG 404 line=%s code=%s cause=%s",
            frame.lineno,
            frame.line,
            type(error.__cause__).__name__,
        )

        raise