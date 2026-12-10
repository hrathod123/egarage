from datetime import timedelta
from decimal import Decimal
from urllib.parse import parse_qs

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from garages.models import Garage
from vehicles.models import Vehicle

from bookings.models import Booking, TimeSlot
from reviews.models import Review

from .models import Service, ServiceCategory
from .search_forms import ServiceSearchForm


class ServiceDiscoveryTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.provider = User.objects.create_user(
            username="discovery_provider",
            role=User.Role.SERVICE_PROVIDER
        )

        cls.customer = User.objects.create_user(
            username="discovery_customer",
            role=User.Role.CUSTOMER
        )

        cls.near_garage = Garage.objects.create(
            provider=cls.provider,
            name="Alpha Auto Care",
            phone="9000000001",
            address="Test West Road",
            city="Ahmedabad",
            state="Gujarat",
            pincode="380001",
            latitude=Decimal("23.000000"),
            longitude=Decimal("72.000000"),
            is_approved=True
        )

        cls.far_garage = Garage.objects.create(
            provider=cls.provider,
            name="Beta Auto Care",
            phone="9000000002",
            address="Test East Road",
            city="Surat",
            state="Gujarat",
            pincode="395001",
            latitude=Decimal("23.000000"),
            longitude=Decimal("72.200000"),
            is_approved=True
        )

        cls.unknown_garage = Garage.objects.create(
            provider=cls.provider,
            name="Gamma Auto Care",
            phone="9000000003",
            address="Test North Road",
            city="Rajkot",
            state="Gujarat",
            pincode="360001",
            is_approved=True
        )

        cls.wash_category = ServiceCategory.objects.create(
            name="Vehicle Washing"
        )

        cls.repair_category = ServiceCategory.objects.create(
            name="Vehicle Repair"
        )

        cls.near_service = Service.objects.create(
            garage=cls.near_garage,
            category=cls.wash_category,
            name="Alpha Car Wash",
            description="Premium exterior cleaning",
            vehicle_type="car",
            price=Decimal("500.00"),
            estimated_duration=45
        )

        cls.far_service = Service.objects.create(
            garage=cls.far_garage,
            category=cls.repair_category,
            name="Beta Car Repair",
            description="Vehicle mechanical inspection",
            vehicle_type="car",
            price=Decimal("1000.00"),
            estimated_duration=90
        )

        cls.unknown_service = Service.objects.create(
            garage=cls.unknown_garage,
            category=cls.wash_category,
            name="Gamma Car Wash",
            description="Interior cleaning",
            vehicle_type="car",
            price=Decimal("700.00"),
            estimated_duration=60
        )

        cls.bike_service = Service.objects.create(
            garage=cls.near_garage,
            category=cls.wash_category,
            name="Delta Bike Wash",
            description="Motorcycle washing",
            vehicle_type="bike",
            price=Decimal("300.00"),
            estimated_duration=30
        )


    # =====================================
    # TEST HELPERS
    # =====================================

    def catalog(self, **filters):

        return self.client.get(
            reverse("services:catalog"),
            filters
        )

    def result_ids(self, response):

        return [
            service.pk
            for service in response.context[
                "page_obj"
            ].object_list
        ]

    def create_test_booking(
        self,
        service,
        rating=None,
        visible=True,
        status=Booking.Status.COMPLETED
    ):

        index = Booking.objects.count() + 1

        vehicle = Vehicle.objects.create(
            owner=self.customer,
            vehicle_type=service.vehicle_type,
            brand="Demo",
            model_name="Test Vehicle",
            registration_number=f"DISCOVERY{index:03d}"
        )

        start = (
            timezone.now()
            - timedelta(days=2)
            + timedelta(hours=index * 3)
        )

        if status != Booking.Status.COMPLETED:

            start = (
                timezone.now()
                + timedelta(days=2)
                + timedelta(hours=index * 3)
            )

        slot = TimeSlot.objects.create(
            garage=service.garage,
            start_time=start,
            end_time=start + timedelta(hours=2)
        )

        booking = Booking.objects.create(
            customer=self.customer,
            vehicle=vehicle,
            service=service,
            slot=slot,
            service_name=service.name,
            booked_price=service.price,
            status=status
        )

        if rating is not None:

            Review.objects.create(
                booking=booking,
                rating=rating,
                is_visible=visible
            )

        return booking


    # =====================================
    # SEARCH AND FILTER TESTS
    # =====================================

    def test_public_catalog_without_login(self):

        response = self.catalog()

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.context["page_obj"].paginator.count,
            4
        )

    def test_keyword_search(self):

        response = self.catalog(
            q="exterior cleaning"
        )

        self.assertEqual(
            self.result_ids(response),
            [self.near_service.pk]
        )

        response = self.catalog(
            q="beta auto care"
        )

        self.assertEqual(
            self.result_ids(response),
            [self.far_service.pk]
        )

    def test_city_and_location_search(self):

        for location in [
            "Ahmedabad",
            "380001",
            "West Road"
        ]:

            with self.subTest(location=location):

                response = self.catalog(
                    location=location
                )

                self.assertEqual(
                    set(self.result_ids(response)),
                    {
                        self.near_service.pk,
                        self.bike_service.pk
                    }
                )

    def test_vehicle_type_filter(self):

        response = self.catalog(
            vehicle_type="bike"
        )

        self.assertEqual(
            self.result_ids(response),
            [self.bike_service.pk]
        )

    def test_service_category_filter(self):

        response = self.catalog(
            category=self.repair_category.pk
        )

        self.assertEqual(
            self.result_ids(response),
            [self.far_service.pk]
        )

    def test_price_range_filter(self):

        response = self.catalog(
            min_price="500",
            max_price="700"
        )

        self.assertEqual(
            set(self.result_ids(response)),
            {
                self.near_service.pk,
                self.unknown_service.pk
            }
        )

    def test_combined_filters(self):

        response = self.catalog(
            q="wash",
            location="Ahmedabad",
            category=self.wash_category.pk,
            vehicle_type="car",
            min_price="400",
            max_price="600"
        )

        self.assertEqual(
            self.result_ids(response),
            [self.near_service.pk]
        )


    # =====================================
    # VALIDATION TESTS
    # =====================================

    def test_invalid_price_range(self):

        response = self.catalog(
            min_price="1000",
            max_price="200"
        )

        self.assertIn(
            "max_price",
            response.context["form"].errors
        )

        self.assertEqual(
            self.result_ids(response),
            []
        )

    def test_invalid_coordinates(self):

        form = ServiceSearchForm({
            "latitude": "91",
            "longitude": "181"
        })

        self.assertFalse(form.is_valid())

        self.assertIn("latitude", form.errors)
        self.assertIn("longitude", form.errors)

    def test_incomplete_location_rejected(self):

        form = ServiceSearchForm({
            "latitude": "23.000000",
            "sort": "nearest"
        })

        self.assertFalse(form.is_valid())

        self.assertTrue(
            form.non_field_errors()
        )

    def test_nearest_and_radius_require_location(self):

        for data in [
            {"sort": "nearest"},
            {"radius": 10}
        ]:

            with self.subTest(data=data):

                form = ServiceSearchForm(data)

                self.assertFalse(
                    form.is_valid()
                )

    def test_invalid_sort_and_radius(self):

        form = ServiceSearchForm({
            "sort": "invalid",
            "radius": 501
        })

        self.assertFalse(form.is_valid())

        self.assertIn("sort", form.errors)
        self.assertIn("radius", form.errors)

    def test_inactive_category_filter_rejected(self):

        self.wash_category.is_active = False

        self.wash_category.save()

        response = self.catalog(
            category=self.wash_category.pk
        )

        self.assertIn(
            "category",
            response.context["form"].errors
        )


    # =====================================
    # SORTING TESTS
    # =====================================

    def test_price_sorting(self):

        response = self.catalog(
            sort="price_low"
        )

        self.assertEqual(
            self.result_ids(response),
            [
                self.bike_service.pk,
                self.near_service.pk,
                self.unknown_service.pk,
                self.far_service.pk
            ]
        )

        response = self.catalog(
            sort="price_high"
        )

        self.assertEqual(
            self.result_ids(response),
            [
                self.far_service.pk,
                self.unknown_service.pk,
                self.near_service.pk,
                self.bike_service.pk
            ]
        )

    def test_rating_sorting(self):

        self.create_test_booking(
            self.near_service,
            rating=5
        )

        self.create_test_booking(
            self.far_service,
            rating=3
        )

        response = self.catalog(
            sort="rating"
        )

        services = response.context[
            "page_obj"
        ].object_list

        self.assertEqual(
            services[0].pk,
            self.near_service.pk
        )

        self.assertEqual(
            services[1].pk,
            self.far_service.pk
        )

        self.assertEqual(
            services[0].average_rating,
            5.0
        )

        self.assertIsNone(
            services[-1].average_rating
        )

    def test_rating_average_and_hidden_reviews(self):

        self.create_test_booking(
            self.near_service,
            rating=5
        )

        self.create_test_booking(
            self.near_service,
            rating=3
        )

        self.create_test_booking(
            self.near_service,
            rating=1,
            visible=False
        )

        response = self.catalog(
            q="Alpha Car Wash"
        )

        service = response.context[
            "page_obj"
        ].object_list[0]

        self.assertEqual(
            service.average_rating,
            4.0
        )

        self.assertEqual(
            service.rating_count,
            2
        )

        self.assertEqual(
            service.popularity,
            3
        )

    def test_popularity_sorting(self):

        self.create_test_booking(
            self.near_service
        )

        self.create_test_booking(
            self.far_service
        )

        self.create_test_booking(
            self.far_service
        )

        self.create_test_booking(
            self.near_service,
            status=Booking.Status.CONFIRMED
        )

        response = self.catalog(
            sort="popular"
        )

        services = response.context[
            "page_obj"
        ].object_list

        self.assertEqual(
            services[0].pk,
            self.far_service.pk
        )

        self.assertEqual(
            services[0].popularity,
            2
        )

        self.assertEqual(
            services[1].popularity,
            1
        )

    def test_nearest_sorting(self):

        response = self.catalog(
            latitude="23.000000",
            longitude="72.000000",
            sort="nearest",
            vehicle_type="car"
        )

        services = response.context[
            "page_obj"
        ].object_list

        self.assertEqual(
            [service.pk for service in services],
            [
                self.near_service.pk,
                self.far_service.pk,
                self.unknown_service.pk
            ]
        )

        self.assertAlmostEqual(
            services[0].distance_km,
            0.0,
            places=2
        )

        self.assertGreater(
            services[1].distance_km,
            20
        )

        self.assertLess(
            services[1].distance_km,
            21
        )

        self.assertIsNone(
            services[2].distance_km
        )

    def test_radius_filter(self):

        response = self.catalog(
            latitude="23.000000",
            longitude="72.000000",
            radius=5
        )

        self.assertEqual(
            set(self.result_ids(response)),
            {
                self.near_service.pk,
                self.bike_service.pk
            }
        )


    # =====================================
    # PUBLIC VISIBILITY AND SECURITY
    # =====================================

    def test_inactive_service_hidden(self):

        self.near_service.is_active = False

        self.near_service.save()

        response = self.catalog()

        self.assertNotIn(
            self.near_service.pk,
            self.result_ids(response)
        )

        response = self.client.get(
            reverse(
                "services:detail",
                args=[self.near_service.pk]
            )
        )

        self.assertEqual(response.status_code, 404)

    def test_unapproved_and_inactive_garage_hidden(self):

        for approved, active in [
            (False, True),
            (True, False)
        ]:

            with self.subTest(
                approved=approved,
                active=active
            ):

                Garage.objects.filter(
                    pk=self.near_garage.pk
                ).update(
                    is_approved=approved,
                    is_active=active
                )

                response = self.catalog()

                self.assertNotIn(
                    self.near_service.pk,
                    self.result_ids(response)
                )

                response = self.client.get(
                    reverse(
                        "services:garage_detail",
                        args=[self.near_garage.pk]
                    )
                )

                self.assertEqual(
                    response.status_code,
                    404
                )

    def test_inactive_provider_hidden(self):

        self.provider.is_active = False

        self.provider.save()

        response = self.catalog()

        self.assertEqual(
            self.result_ids(response),
            []
        )

        response = self.client.get(
            reverse(
                "services:garage_detail",
                args=[self.near_garage.pk]
            )
        )

        self.assertEqual(response.status_code, 404)

    def test_public_garage_detail(self):

        self.create_test_booking(
            self.near_service,
            rating=4
        )

        response = self.client.get(
            reverse(
                "services:garage_detail",
                args=[self.near_garage.pk]
            )
        )

        self.assertEqual(response.status_code, 200)

        self.assertContains(
            response,
            self.near_garage.name
        )

        self.assertContains(
            response,
            self.near_service.name
        )

        self.assertNotContains(
            response,
            self.far_service.name
        )

        self.assertEqual(
            response.context["metrics"]["average_rating"],
            4.0
        )

    def test_public_service_detail_has_garage_link(self):

        response = self.client.get(
            reverse(
                "services:detail",
                args=[self.near_service.pk]
            )
        )

        self.assertEqual(response.status_code, 200)

        self.assertContains(
            response,
            reverse(
                "services:garage_detail",
                args=[self.near_garage.pk]
            )
        )

    def test_catalog_is_read_only(self):

        response = self.client.post(
            reverse("services:catalog"),
            {"q": "wash"}
        )

        self.assertEqual(
            response.status_code,
            405
        )


    # =====================================
    # MAP TESTS
    # =====================================

    def test_map_deduplicates_garage_markers(self):

        response = self.catalog()

        markers = response.context["map_markers"]

        self.assertEqual(len(markers), 2)

        self.assertEqual(
            {marker["id"] for marker in markers},
            {
                self.near_garage.pk,
                self.far_garage.pk
            }
        )

        near_marker = next(
            marker
            for marker in markers
            if marker["id"] == self.near_garage.pk
        )

        self.assertEqual(
            near_marker["service_count"],
            2
        )

        self.assertNotIn(
            "customer",
            near_marker
        )

    def test_map_excludes_unapproved_garages(self):

        self.near_garage.is_approved = False

        self.near_garage.save()

        response = self.catalog()

        self.assertNotIn(
            self.near_garage.pk,
            {
                marker["id"]
                for marker in response.context["map_markers"]
            }
        )

    def test_location_response_privacy_headers(self):

        response = self.catalog(
            latitude="23.000",
            longitude="72.000",
            sort="nearest"
        )

        self.assertIn(
            "no-store",
            response.headers["Cache-Control"]
        )

        self.assertEqual(
            response.headers["Referrer-Policy"],
            "strict-origin-when-cross-origin"
        )


    # =====================================
    # PAGINATION TESTS
    # =====================================

    def test_pagination_preserves_filters(self):

        for index in range(15):

            Service.objects.create(
                garage=self.near_garage,
                category=self.wash_category,
                name=f"Extra Wash {index:02d}",
                description="Pagination test",
                vehicle_type="car",
                price=Decimal("600.00"),
                estimated_duration=45
            )

        response = self.catalog(
            q="wash",
            location="Ahmedabad",
            sort="price_low",
            page=2
        )

        page_obj = response.context["page_obj"]

        self.assertEqual(
            page_obj.number,
            2
        )

        self.assertEqual(
            page_obj.paginator.num_pages,
            2
        )

        self.assertEqual(
            page_obj.paginator.count,
            17
        )

        params = parse_qs(
            response.context["querystring"]
        )

        self.assertEqual(
            params["location"],
            ["Ahmedabad"]
        )

        self.assertEqual(
            params["sort"],
            ["price_low"]
        )

        self.assertNotIn("page", params)