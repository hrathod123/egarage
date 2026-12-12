from asgiref.sync import async_to_sync

from channels.generic.websocket import (
    JsonWebsocketConsumer
)

from accounts.models import User

from .access import accessible_bookings
from .events import booking_group


class BookingTrackingConsumer(
    JsonWebsocketConsumer
):

    def has_booking_access(self):

        session_user = self.scope.get("user")

        if (

            session_user is None

            or not session_user.is_authenticated

        ):

            return False

        user = User.objects.filter(

            pk=session_user.pk,

            is_active=True

        ).first()

        if user is None:

            return False

        return accessible_bookings(
            user
        ).filter(

            pk=self.booking_id

        ).exists()


    def connect(self):

        self.booking_id = self.scope[
            "url_route"
        ]["kwargs"]["booking_id"]

        self.joined_group = False

        if not self.has_booking_access():

            self.close(code=4403)

            return

        self.group_name = booking_group(
            self.booking_id
        )

        async_to_sync(
            self.channel_layer.group_add
        )(
            self.group_name,
            self.channel_name
        )

        self.joined_group = True

        self.accept()

        self.send_json({
            "type": "connected"
        })


    def disconnect(self, close_code):

        if getattr(
            self,
            "joined_group",
            False
        ):

            async_to_sync(
                self.channel_layer.group_discard
            )(
                self.group_name,
                self.channel_name
            )


    def receive(self, text_data=None, bytes_data=None, **kwargs):

        # This socket is receive-only for the browser.
        # Writes must use CSRF-protected HTTP POST endpoints.

        self.close(code=4400)


    def booking_changed(self, event):

        if not self.has_booking_access():

            self.close(code=4403)

            return

        self.send_json({

            "type": "booking_update"

        })