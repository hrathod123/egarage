
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

from .deployment_health import health
from .deployment_media import media_image


admin.site.site_header = "eGarage Administration"
admin.site.site_title = "eGarage Admin"
admin.site.index_title = "Welcome to eGarage Dashboard"


urlpatterns = [
    path("healthz/", health, name="deployment_health"),
    path("admin/", admin.site.urls),
    path("", include("core.urls")),
    path("accounts/", include("accounts.urls")),
    path("dashboard/admin/", include("adminanalytics.urls")),
    path("dashboard/", include("dashboard.urls")),
    path("vehicles/", include("vehicles.urls")),
    path("garages/", include("garages.urls")),
    path("services/", include("services.urls")),
    path("bookings/", include("bookings.urls")),
    path("notifications/", include("notifications.urls")),
    path("communications/", include("communications.urls")),
    path("payments/", include("checkout.urls")),
    path("reviews/", include("reviews.urls")),
    path("support/", include("supportdesk.urls")),
]


if getattr(settings, "USE_SUPABASE_STORAGE", False) or not settings.DEBUG:

    urlpatterns += [
        path(
            "media/<path:name>",
            media_image,
            name="deployment_media"
        )
    ]

else:

    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT
    )


handler400 = "qualitygate.errors.bad_request"
handler403 = "qualitygate.errors.forbidden"
handler404 = "qualitygate.errors.not_found"
handler500 = "qualitygate.errors.server_error"
