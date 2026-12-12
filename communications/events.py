import logging

from asgiref.sync import async_to_sync

from channels.layers import get_channel_layer

from django.db import transaction


logger = logging.getLogger(__name__)


def booking_group(booking_id):

    return f"booking.{int(booking_id)}"


def publish_booking_update(booking_id):

    def broadcast():

        try:

            channel_layer = get_channel_layer()

            if channel_layer is None:

                return

            async_to_sync(
                channel_layer.group_send
            )(
                booking_group(booking_id),
                {
                    "type": "booking.changed"
                }
            )

        except Exception:

            logger.exception(
                "Unable to broadcast booking update."
            )

    transaction.on_commit(broadcast)