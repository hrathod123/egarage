"""Review visibility, scoping and dynamic ratings. No denormalized counters."""
from django.db.models import Avg, Count, OuterRef, Subquery, IntegerField, FloatField, Value
from django.db.models.functions import Coalesce
from bookings.models import Booking
from garages.models import Garage
from services.models import Service
from .models import Review


def public_services():
    return Service.objects.filter(is_active=True, category__is_active=True,
                                  garage__is_active=True, garage__is_approved=True)


def public_garages():
    return Garage.objects.filter(is_active=True, is_approved=True)


def review_records():
    return Review.objects.select_related('booking__customer', 'booking__service__garage',
                                         'booking__service__category').order_by('-created_at', '-pk')


def public_reviews():
    # Keep historical reviews privately available even if the listing is no longer public.
    return review_records().filter(is_visible=True, booking__status=Booking.Status.COMPLETED,
                                   booking__service__in=public_services())


def rating_summary(queryset):
    return queryset.aggregate(average=Avg('rating'), count=Count('pk'))


def with_rating(queryset, field):
    # Subqueries avoid inflated counts when the outer query joins other tables.
    grouped = public_reviews().filter(**{field: OuterRef('pk')}).order_by().values(field).annotate(
        mean=Avg('rating'), total=Count('pk'))
    return queryset.annotate(
        review_average=Subquery(grouped.values('mean')[:1], output_field=FloatField()),
        review_count=Coalesce(Subquery(grouped.values('total')[:1], output_field=IntegerField()), Value(0)),
    )


def top_services():
    return with_rating(public_services().select_related('garage', 'category'), 'booking__service_id').filter(
        review_count__gt=0).order_by('-review_average', '-review_count', 'pk')


def top_garages():
    return with_rating(public_garages(), 'booking__service__garage_id').filter(
        review_count__gt=0).order_by('-review_average', '-review_count', 'pk')
