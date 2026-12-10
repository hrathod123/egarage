from django.urls import path

from . import views


app_name = "services"


urlpatterns = [

    # Public service pages

    path(
        "",
        views.service_catalog,
        name="catalog"
    ),

    path(
        "<int:pk>/",
        views.service_detail,
        name="detail"
    ),

    # Provider service management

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

    # Admin service category management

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