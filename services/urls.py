from django.urls import path

from . import views
from . import discovery_views


app_name = "services"


urlpatterns = [

    # =====================================
    # PUBLIC SERVICE DISCOVERY
    # =====================================

    path(
        "",
        discovery_views.service_catalog,
        name="catalog"
    ),

    path(
        "<int:pk>/",
        discovery_views.public_service_detail,
        name="detail"
    ),

    path(
        "garage/<int:pk>/",
        discovery_views.public_garage_detail,
        name="garage_detail"
    ),

    # =====================================
    # PROVIDER SERVICE MANAGEMENT
    # =====================================

    path(
        "manage/",
        views.provider_service_list,
        name="provider_list"
    ),

    path(
        "manage/add/",
        views.provider_service_create,
        name="provider_create"
    ),

    path(
        "manage/<int:pk>/",
        views.provider_service_detail,
        name="provider_detail"
    ),

    path(
        "manage/<int:pk>/edit/",
        views.provider_service_update,
        name="provider_update"
    ),

    path(
        "manage/<int:pk>/status/",
        views.provider_service_status,
        name="provider_status"
    ),

    # =====================================
    # ADMIN CATEGORY MANAGEMENT
    # =====================================

    path(
        "categories/manage/",
        views.category_list,
        name="category_list"
    ),

    path(
        "categories/manage/add/",
        views.category_create,
        name="category_create"
    ),

    path(
        "categories/manage/<int:pk>/edit/",
        views.category_update,
        name="category_update"
    ),

    path(
        "categories/manage/<int:pk>/status/",
        views.category_status,
        name="category_status"
    ),

]