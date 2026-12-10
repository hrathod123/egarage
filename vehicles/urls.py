from django.urls import path

from . import views


app_name = "vehicles"


urlpatterns = [

    path(
        "",
        views.vehicle_list,
        name="list"
    ),

    path(
        "add/",
        views.vehicle_create,
        name="create"
    ),

    path(
        "<int:pk>/",
        views.vehicle_detail,
        name="detail"
    ),

    path(
        "<int:pk>/edit/",
        views.vehicle_update,
        name="update"
    ),

    path(
        "<int:pk>/deactivate/",
        views.vehicle_deactivate,
        name="deactivate"
    ),

    path(
        "<int:pk>/restore/",
        views.vehicle_restore,
        name="restore"
    ),

]