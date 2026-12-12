from datetime import timedelta
from decimal import Decimal

from asgiref.sync import async_to_sync, sync_to_async

from channels.testing import WebsocketCommunicator

from django.conf import settings

from django.core.exceptions import (
    PermissionDenied,
    ValidationError
)

from django.test import (
    Client,
    TestCase,
    TransactionTestCase,
    override_settings
)

from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from garages.models import Garage
from services.models import Service, ServiceCategory
from vehicles.models import Vehicle

from bookings.models import (
    Booking,
    TimeSlot,
    ServiceStatusHistory
)

from notifications.models import Notification

from communications.models import Message

from communications.operations import (
    update_service_status,
    send_booking_message
)


TEST_CHANNEL_LAYERS = {

    "default": {

        "BACKEND":
            "channels.layers.InMemoryChannelLayer"

    }

}


# =========================================
# SHARED TEST FIXTURES
# =========================================

def create_fixtures(obj):

    obj.provider = User.objects.create_user(

        username="tracking_provider",

        role=User.Role.SERVICE_PROVIDER

    )

    obj.customer = User.objects.create_user(

        username="tracking_customer",

        role=User.Role.CUSTOMER

    )

    obj.other_customer = User.objects.create_user(

        username="tracking_other_customer",

        role=User.Role.CUSTOMER

    )

    obj.other_provider = User.objects.create_user(

        username="tracking_other_provider",

        role=User.Role.SERVICE_PROVIDER

    )

    obj.admin = User.objects.create_superuser(

        username="tracking_admin",

        password="TestOnly!Tracking928"

    )

    obj.garage = Garage.objects.create(

        provider=obj.provider,

        name="Tracking Test Garage",

        phone="9000000001",

        address="Test address",

        city="Ahmedabad",

        state="Gujarat",

        pincode="380001",

        is_active=True,

        is_approved=True

    )

    obj.category = ServiceCategory.objects.create(

        name="Tracking Maintenance"

    )

    obj.service = Service.objects.create(

        garage=obj.garage,

        category=obj.category,

        name="Tracking Test Service",

        description="Service tracking test",

        vehicle_type="bike",

        price=Decimal("499.00"),

        estimated_duration=60

    )

    obj.vehicle = Vehicle.objects.create(

        owner=obj.customer,

        vehicle_type="bike",

        brand="Hero",

        model_name="Splendor",

        registration_number="TRACKTEST001"

    )

    start = timezone.now() - timedelta(minutes=10)

    obj.slot = TimeSlot.objects.create(

        garage=obj.garage,

        start_time=start,

        end_time=start + timedelta(hours=2),

        is_active=True

    )

    obj.booking = Booking.objects.create(

        customer=obj.customer,

        vehicle=obj.vehicle,

        service=obj.service,

        slot=obj.slot,

        service_name=obj.service.name,

        booked_price=obj.service.price,

        status=Booking.Status.CONFIRMED

    )


# =========================================
# FUNCTIONAL AND SECURITY TESTS
# =========================================

@override_settings(
    CHANNEL_LAYERS=TEST_CHANNEL_LAYERS
)
class TrackingTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        create_fixtures(cls)


    def test_customer_can_track_own_booking(self):

        self.client.force_login(self.customer)

        response = self.client.get(

            reverse(
                "communications:tracking",
                args=[self.booking.pk]
            )

        )

        self.assertEqual(response.status_code, 200)

        self.assertContains(
            response,
            self.service.name
        )


    def test_provider_can_track_own_booking(self):

        self.client.force_login(self.provider)

        response = self.client.get(

            reverse(
                "communications:tracking",
                args=[self.booking.pk]
            )

        )

        self.assertEqual(response.status_code, 200)

        self.assertTrue(
            response.context["state"]["can_manage"]
        )


    def test_other_customer_cannot_track_booking(self):

        self.client.force_login(self.other_customer)

        for route in ["tracking", "state"]:

            response = self.client.get(

                reverse(
                    f"communications:{route}",
                    args=[self.booking.pk]
                )

            )

            self.assertEqual(
                response.status_code, 404
            )


    def test_other_provider_cannot_track_booking(self):

        self.client.force_login(self.other_provider)

        response = self.client.get(

            reverse(
                "communications:tracking",
                args=[self.booking.pk]
            )

        )

        self.assertEqual(response.status_code, 404)


    def test_provider_can_start_service(self):

        update_service_status(

            self.provider,

            self.booking.pk,

            Booking.Status.IN_PROGRESS,

            "Engine inspection started."

        )

        self.booking.refresh_from_db()

        self.assertEqual(

            self.booking.status,

            Booking.Status.IN_PROGRESS

        )

        self.assertTrue(

            ServiceStatusHistory.objects.filter(

                booking=self.booking,

                new_status=Booking.Status.IN_PROGRESS

            ).exists()

        )

        self.assertEqual(

            Notification.objects.filter(

                booking=self.booking,

                notification_type="service"

            ).count(),

            2

        )


    def test_provider_can_complete_service(self):

        update_service_status(

            self.provider,

            self.booking.pk,

            Booking.Status.IN_PROGRESS

        )

        update_service_status(

            self.provider,

            self.booking.pk,

            Booking.Status.COMPLETED

        )

        self.booking.refresh_from_db()

        self.assertEqual(

            self.booking.status,

            Booking.Status.COMPLETED

        )


    def test_cannot_skip_in_progress_status(self):

        with self.assertRaises(ValidationError):

            update_service_status(

                self.provider,

                self.booking.pk,

                Booking.Status.COMPLETED

            )


    def test_cannot_start_before_appointment(self):

        start = timezone.now() + timedelta(days=1)

        TimeSlot.objects.filter(
            pk=self.slot.pk
        ).update(

            start_time=start,

            end_time=start + timedelta(hours=2)

        )

        with self.assertRaises(ValidationError):

            update_service_status(

                self.provider,

                self.booking.pk,

                Booking.Status.IN_PROGRESS

            )


    def test_customer_cannot_update_status(self):

        with self.assertRaises(PermissionDenied):

            update_service_status(

                self.customer,

                self.booking.pk,

                Booking.Status.IN_PROGRESS

            )


    def test_cancelled_booking_cannot_start(self):

        Booking.objects.filter(
            pk=self.booking.pk
        ).update(
            status=Booking.Status.CANCELLED
        )

        with self.assertRaises(ValidationError):

            update_service_status(

                self.provider,

                self.booking.pk,

                Booking.Status.IN_PROGRESS

            )


    def test_completed_booking_cannot_restart(self):

        Booking.objects.filter(
            pk=self.booking.pk
        ).update(
            status=Booking.Status.COMPLETED
        )

        with self.assertRaises(ValidationError):

            update_service_status(

                self.provider,

                self.booking.pk,

                Booking.Status.IN_PROGRESS

            )


    def test_customer_can_send_message(self):

        message = send_booking_message(

            self.customer,

            self.booking.pk,

            "Is my vehicle ready?"

        )

        self.assertEqual(
            message.sender,
            self.customer
        )

        self.assertTrue(

            Notification.objects.filter(

                booking=self.booking,

                user=self.provider,

                notification_type="message"

            ).exists()

        )


    def test_provider_can_reply(self):

        message = send_booking_message(

            self.provider,

            self.booking.pk,

            "Your vehicle inspection is in progress."

        )

        self.assertEqual(
            message.sender,
            self.provider
        )

        self.assertTrue(

            Notification.objects.filter(

                booking=self.booking,

                user=self.customer,

                notification_type="message"

            ).exists()

        )


    def test_other_user_cannot_send_message(self):

        for user in [
            self.other_customer,
            self.other_provider,
            self.admin
        ]:

            with self.subTest(user=user.username):

                with self.assertRaises(PermissionDenied):

                    send_booking_message(

                        user,

                        self.booking.pk,

                        "Unauthorized message"

                    )


    def test_empty_and_long_message_rejected(self):

        for message in ["   ", "a" * 2001]:

            with self.subTest(length=len(message)):

                with self.assertRaises(ValidationError):

                    send_booking_message(

                        self.customer,

                        self.booking.pk,

                        message

                    )


    def test_completed_chat_is_read_only(self):

        Booking.objects.filter(
            pk=self.booking.pk
        ).update(
            status=Booking.Status.COMPLETED
        )

        with self.assertRaises(PermissionDenied):

            send_booking_message(

                self.customer,

                self.booking.pk,

                "New message"

            )


    def test_admin_cannot_read_private_chat_state(self):

        send_booking_message(

            self.customer,

            self.booking.pk,

            "Private test conversation"

        )

        self.client.force_login(self.admin)

        response = self.client.get(

            reverse(
                "communications:state",
                args=[self.booking.pk]
            )

        )

        self.assertEqual(response.status_code, 200)

        self.assertFalse(
            response.json()["can_chat"]
        )

        self.assertEqual(
            response.json()["messages"],
            []
        )


    def test_chat_html_is_escaped(self):

        send_booking_message(

            self.customer,

            self.booking.pk,

            "<script>alert('test')</script>"

        )

        self.client.force_login(self.provider)

        response = self.client.get(

            reverse(
                "communications:tracking",
                args=[self.booking.pk]
            )

        )

        self.assertContains(
            response,
            "&lt;script&gt;"
        )

        self.assertNotContains(
            response,
            "<script>alert('test')</script>"
        )


    def test_chat_requires_post_and_csrf(self):

        self.client.force_login(self.customer)

        url = reverse(

            "communications:message_send",

            args=[self.booking.pk]

        )

        self.assertEqual(

            self.client.get(url).status_code,

            405

        )

        csrf_client = Client(
            enforce_csrf_checks=True
        )

        csrf_client.force_login(self.customer)

        response = csrf_client.post(

            url,

            {"message": "Test message"}

        )

        self.assertEqual(response.status_code, 403)


    def test_status_update_requires_csrf(self):

        csrf_client = Client(
            enforce_csrf_checks=True
        )

        csrf_client.force_login(self.provider)

        response = csrf_client.post(

            reverse(
                "communications:change_status",
                args=[self.booking.pk]
            ),

            {"new_status": "in_progress"}

        )

        self.assertEqual(response.status_code, 403)


# =========================================
# WEBSOCKET INTEGRATION TESTS
# =========================================

@override_settings(

    CHANNEL_LAYERS=TEST_CHANNEL_LAYERS,

    ALLOWED_HOSTS=["testserver"]

)
class TrackingWebSocketTests(TransactionTestCase):

    def setUp(self):

        create_fixtures(self)


    def websocket_headers(self, user):

        client = Client()

        client.force_login(user)

        cookie = client.cookies[
            settings.SESSION_COOKIE_NAME
        ].value

        return [

            (
                b"cookie",

                (
                    f"{settings.SESSION_COOKIE_NAME}="
                    f"{cookie}"
                ).encode()
            ),

            (b"origin", b"http://testserver"),

            (b"host", b"testserver")

        ]


    def test_websocket_receives_real_message_event(self):

        from config.asgi import application

        headers = self.websocket_headers(
            self.provider
        )

        sender_client = Client()

        sender_client.force_login(self.customer)

        url = reverse(

            "communications:message_send",

            args=[self.booking.pk]

        )

        async def scenario():

            communicator = WebsocketCommunicator(

                application,

                f"/ws/bookings/{self.booking.pk}/",

                headers=headers

            )

            connected, _ = await communicator.connect()

            self.assertTrue(connected)

            try:

                initial = await communicator.receive_json_from(
                    timeout=5
                )

                self.assertEqual(
                    initial["type"],
                    "connected"
                )

                response = await sync_to_async(
                    sender_client.post
                )(

                    url,

                    {"message": "Live chat test"},

                    HTTP_ACCEPT="application/json"

                )

                self.assertEqual(
                    response.status_code,
                    200
                )

                event = await communicator.receive_json_from(
                    timeout=5
                )

                self.assertEqual(

                    event["type"],

                    "booking_update"

                )

            finally:

                await communicator.disconnect()

        async_to_sync(scenario)()

        self.assertTrue(

            Message.objects.filter(

                booking=self.booking,

                sender=self.customer,

                message="Live chat test"

            ).exists()

        )


    def test_unauthorized_websocket_rejected(self):

        from config.asgi import application

        headers = self.websocket_headers(
            self.other_customer
        )

        async def scenario():

            communicator = WebsocketCommunicator(

                application,

                f"/ws/bookings/{self.booking.pk}/",

                headers=headers

            )

            connected, _ = await communicator.connect()

            self.assertFalse(connected)

            await communicator.disconnect()

        async_to_sync(scenario)()


    def test_anonymous_websocket_rejected(self):

        from config.asgi import application

        async def scenario():

            communicator = WebsocketCommunicator(

                application,

                f"/ws/bookings/{self.booking.pk}/",

                headers=[
                    (b"origin", b"http://testserver"),
                    (b"host", b"testserver")
                ]

            )

            connected, _ = await communicator.connect()

            self.assertFalse(connected)

            await communicator.disconnect()

        async_to_sync(scenario)()