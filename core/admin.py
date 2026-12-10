from django.contrib import admin

from vehicles.models import Vehicle
from garages.models import Garage
from services.models import ServiceCategory, Service

from bookings.models import (
    Booking,
    TimeSlot,
    ServiceStatusHistory
)

from payments.models import Payment
from invoices.models import Invoice
from reviews.models import Review
from notifications.models import Notification
from communications.models import Message
from support.models import Dispute


@admin.register(Garage)
class GarageAdmin(admin.ModelAdmin):

    list_display = (
        "name",
        "provider",
        "city",
        "approval_status",
        "is_active",
        "reviewed_at"
    )

    list_filter = (
        "city",
        "is_approved",
        "is_active"
    )

    search_fields = (
        "name",
        "city",
        "provider__username"
    )

    actions = None

    def has_add_permission(self, request):

        return False

    def has_change_permission(self, request, obj=None):

        return False

    def has_delete_permission(self, request, obj=None):

        return False

@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):

    list_display = (
        "name",
        "garage",
        "category",
        "vehicle_type",
        "price",
        "is_active"
    )

    list_filter = (
        "category",
        "vehicle_type",
        "is_active"
    )

    search_fields = (
        "name",
        "garage__name"
    )


@admin.register(Vehicle)
class VehicleAdmin(admin.ModelAdmin):

    list_display = (
        "registration_number",
        "brand",
        "model_name",
        "vehicle_type",
        "owner"
    )

    search_fields = (
        "registration_number",
        "brand",
        "owner__username"
    )


@admin.register(ServiceCategory)
class ServiceCategoryAdmin(admin.ModelAdmin):

    list_display = (
        "name",
        "is_active",
        "created_at"
    )

    search_fields = ("name",)


@admin.register(TimeSlot)
class TimeSlotAdmin(admin.ModelAdmin):

    list_display = (
        "garage",
        "start_time",
        "end_time",
        "is_active"
    )

    list_filter = (
        "garage",
        "is_active"
    )


class ReadOnlyAdmin(admin.ModelAdmin):

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Booking)
class BookingAdmin(ReadOnlyAdmin):

    list_display = (
        "id",
        "customer",
        "vehicle",
        "service",
        "booked_price",
        "status"
    )

    list_filter = ("status",)

    search_fields = (
        "reference",
        "customer__username"
    )


@admin.register(Payment)
class PaymentAdmin(ReadOnlyAdmin):

    list_display = (
        "id",
        "booking",
        "amount",
        "payment_method",
        "status"
    )

    list_filter = (
        "status",
        "payment_method"
    )


@admin.register(Review)
class ReviewAdmin(ReadOnlyAdmin):

    list_display = (
        "id",
        "booking",
        "rating",
        "is_visible",
        "created_at"
    )


@admin.register(Dispute)
class DisputeAdmin(ReadOnlyAdmin):

    list_display = (
        "subject",
        "category",
        "raised_by",
        "assigned_admin",
        "status"
    )

    list_filter = (
        "category",
        "status"
    )


admin.site.register(
    ServiceStatusHistory,
    ReadOnlyAdmin
)

admin.site.register(Invoice, ReadOnlyAdmin)
admin.site.register(Notification, ReadOnlyAdmin)
admin.site.register(Message, ReadOnlyAdmin)