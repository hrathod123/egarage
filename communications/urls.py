from django.urls import path

from . import views


app_name = "communications"


urlpatterns = [

    path(

        "booking/<int:pk>/",

        views.tracking_page,

        name="tracking"

    ),

    path(

        "booking/<int:pk>/state/",

        views.tracking_state,

        name="state"

    ),

    path(

        "booking/<int:pk>/status/",

        views.change_status,

        name="change_status"

    ),

    path(

        "booking/<int:pk>/message/",

        views.message_send,

        name="message_send"

    ),

]