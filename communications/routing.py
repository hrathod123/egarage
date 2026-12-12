from django.urls import path

from .consumers import BookingTrackingConsumer


websocket_urlpatterns = [

    path(

        "ws/bookings/<int:booking_id>/",

        BookingTrackingConsumer.as_asgi()

    ),

]