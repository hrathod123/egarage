from django.db.models import (
    Avg,
    Count,
    Q,
    F,
    Value,
    Case,
    When,
    FloatField,
    IntegerField,
    OuterRef,
    Subquery
)

from django.db.models.functions import (
    Cast,
    Coalesce,
    Radians,
    Sin,
    Cos,
    ACos,
    Greatest,
    Least
)

from accounts.models import User
from garages.models import Garage
from bookings.models import Booking
from reviews.models import Review

from .selectors import public_services


EARTH_RADIUS_KM = 6371.0088


# =========================================
# PUBLIC GARAGE VISIBILITY
# =========================================

def public_garages():

    return Garage.objects.filter(
        is_approved=True,
        is_active=True,
        provider__is_active=True,
        provider__role=User.Role.SERVICE_PROVIDER
    )


# =========================================
# SERVICE RATING AND POPULARITY
# =========================================

def with_service_metrics(queryset):

    visible_reviews = Review.objects.filter(
        booking__service_id=OuterRef("pk"),
        booking__status=Booking.Status.COMPLETED,
        is_visible=True
    ).order_by().values(
        "booking__service_id"
    )

    average_rating = visible_reviews.annotate(
        result=Avg("rating")
    ).values("result")[:1]

    review_count = visible_reviews.annotate(
        result=Count("pk")
    ).values("result")[:1]

    completed_bookings = Booking.objects.filter(
        service_id=OuterRef("pk"),
        status=Booking.Status.COMPLETED
    ).order_by().values(
        "service_id"
    ).annotate(
        result=Count("pk")
    ).values("result")[:1]

    return queryset.annotate(

        average_rating=Subquery(
            average_rating,
            output_field=FloatField()
        ),

        rating_count=Coalesce(
            Subquery(
                review_count,
                output_field=IntegerField()
            ),
            Value(0)
        ),

        popularity=Coalesce(
            Subquery(
                completed_bookings,
                output_field=IntegerField()
            ),
            Value(0)
        )

    )


# =========================================
# GARAGE RATING AND POPULARITY
# =========================================

def garage_metrics(garage):

    reviews = Review.objects.filter(
        booking__service__garage=garage,
        booking__status=Booking.Status.COMPLETED,
        is_visible=True
    )

    metrics = reviews.aggregate(
        average_rating=Avg("rating"),
        rating_count=Count("pk")
    )

    metrics["popularity"] = Booking.objects.filter(
        service__garage=garage,
        status=Booking.Status.COMPLETED
    ).count()

    return metrics


# =========================================
# GEOGRAPHICAL DISTANCE
# =========================================

def with_distance(queryset, latitude, longitude):

    if latitude is None or longitude is None:

        return queryset.annotate(
            distance_km=Value(
                None,
                output_field=FloatField()
            )
        )

    user_latitude = Radians(
        Value(float(latitude))
    )

    user_longitude = Radians(
        Value(float(longitude))
    )

    garage_latitude = Radians(
        Cast(
            F("garage__latitude"),
            FloatField()
        )
    )

    garage_longitude = Radians(
        Cast(
            F("garage__longitude"),
            FloatField()
        )
    )

    cosine_angle = (
        Sin(user_latitude)
        * Sin(garage_latitude)
        +
        Cos(user_latitude)
        * Cos(garage_latitude)
        * Cos(
            garage_longitude - user_longitude
        )
    )

    # Clamp floating-point values into [-1, 1].
    # This prevents ACos domain errors.

    safe_cosine = Greatest(
        Value(-1.0),
        Least(
            Value(1.0),
            cosine_angle
        )
    )

    distance = (
        Value(EARTH_RADIUS_KM)
        * ACos(safe_cosine)
    )

    return queryset.annotate(

        distance_km=Case(

            When(
                garage__latitude__isnull=True,
                then=Value(None)
            ),

            When(
                garage__longitude__isnull=True,
                then=Value(None)
            ),

            default=distance,

            output_field=FloatField()
        )

    )


# =========================================
# ADVANCED SERVICE SEARCH
# =========================================

def search_services(filters):

    queryset = public_services()

    keyword = filters.get("q", "")

    location = filters.get("location", "")

    vehicle_type = filters.get("vehicle_type")

    category = filters.get("category")

    min_price = filters.get("min_price")

    max_price = filters.get("max_price")

    latitude = filters.get("latitude")

    longitude = filters.get("longitude")

    radius = filters.get("radius")

    sort = filters.get("sort", "name")

    # Keyword search

    if keyword:

        queryset = queryset.filter(

            Q(name__icontains=keyword)

            | Q(description__icontains=keyword)

            | Q(category__name__icontains=keyword)

            | Q(garage__name__icontains=keyword)

        )

    # Location search

    if location:

        queryset = queryset.filter(

            Q(garage__city__icontains=location)

            | Q(garage__state__icontains=location)

            | Q(garage__address__icontains=location)

            | Q(garage__pincode__icontains=location)

        )

    # Vehicle type

    if vehicle_type:

        queryset = queryset.filter(
            vehicle_type=vehicle_type
        )

    # Service category

    if category:

        queryset = queryset.filter(
            category=category
        )

    # Price range

    if min_price is not None:

        queryset = queryset.filter(
            price__gte=min_price
        )

    if max_price is not None:

        queryset = queryset.filter(
            price__lte=max_price
        )

    # Rating and popularity metrics

    queryset = with_service_metrics(
        queryset
    )

    # Distance calculation

    queryset = with_distance(
        queryset,
        latitude,
        longitude
    )

    # Nearby radius

    if radius is not None:

        queryset = queryset.filter(
            distance_km__lte=radius
        )

    # Sorting

    if sort == "price_low":

        queryset = queryset.order_by(
            "price",
            "name",
            "pk"
        )

    elif sort == "price_high":

        queryset = queryset.order_by(
            "-price",
            "name",
            "pk"
        )

    elif sort == "rating":

        queryset = queryset.order_by(
            F("average_rating").desc(
                nulls_last=True
            ),
            "-rating_count",
            "name",
            "pk"
        )

    elif sort == "popular":

        queryset = queryset.order_by(
            "-popularity",
            "name",
            "pk"
        )

    elif sort == "nearest":

        queryset = queryset.order_by(
            F("distance_km").asc(
                nulls_last=True
            ),
            "name",
            "pk"
        )

    elif sort == "newest":

        queryset = queryset.order_by(
            "-created_at",
            "-pk"
        )

    else:

        queryset = queryset.order_by(
            "name",
            "pk"
        )

    return queryset