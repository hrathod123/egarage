from django.urls import path

from . import views


app_name = "garages"


urlpatterns = [

    path(
        "profile/",
        views.provider_profile,
        name="profile"
    ),

    path(
        "profile/edit/",
        views.provider_profile_edit,
        name="profile_edit"
    ),

    path(
        "",
        views.garage_list,
        name="list"
    ),

    path(
        "add/",
        views.garage_create,
        name="create"
    ),

    path(
        "<int:pk>/",
        views.garage_detail,
        name="detail"
    ),

    path(
        "<int:pk>/edit/",
        views.garage_update,
        name="update"
    ),

    path(
        "<int:pk>/deactivate/",
        views.garage_deactivate,
        name="deactivate"
    ),

    path(
        "<int:pk>/restore/",
        views.garage_restore,
        name="restore"
    ),

    path(
        "review/",
        views.garage_review_list,
        name="review_list"
    ),

    path(
        "review/<int:pk>/",
        views.garage_review_detail,
        name="review_detail"
    ),

]