#This configuration enables the Django administration panel and local media file handling.
#We will add customer, service provider and other application URLs during their respective development stages.

from django.contrib import admin
from django.urls import path

from django.conf import settings
from django.conf.urls.static import static


admin.site.site_header = "eGarage Administration"
admin.site.site_title = "eGarage Admin"
admin.site.index_title = "Welcome to eGarage Dashboard"


urlpatterns = [
    path("admin/", admin.site.urls),
]


if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT
    )