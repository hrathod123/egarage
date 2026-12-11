from django.urls import path

from . import views


app_name = "bookings"


urlpatterns = [

    # Provider appointment time slots

    path(
        "slots/",
        views.slot_list,
        name="slot_list"
    ),

    path(
        "slots/add/",
        views.slot_create,
        name="slot_create"
    ),

    path(
        "slots/<int:pk>/status/",
        views.slot_status,
        name="slot_status"
    ),

    # Customer appointment creation

    path(
        "service/<int:service_id>/book/",
        views.booking_create,
        name="create"
    ),

    # Role-based booking management

    path(
        "",
        views.booking_list,
        name="list"
    ),

    path(
        "<int:pk>/",
        views.booking_detail,
        name="detail"
    ),

    path(
        "<int:pk>/cancel/",
        views.booking_cancel,
        name="cancel"
    ),

]