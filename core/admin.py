from django.contrib import admin

from vehicles.models import Vehicle
from garages.models import Garage

from services.models import (
    ServiceCategory,
    Service
)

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


# =========================================
# READ-ONLY ADMIN BASE CLASS
# =========================================

class ReadOnlyAdmin(admin.ModelAdmin):

    actions = None

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


# =========================================
# GARAGE ADMIN
# =========================================

@admin.register(Garage)
class GarageAdmin(ReadOnlyAdmin):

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


# =========================================
# SERVICE ADMIN
# =========================================

@admin.register(Service)
class ServiceAdmin(ReadOnlyAdmin):

    list_display = (
        "name",
        "garage",
        "category",
        "vehicle_type",
        "price",
        "estimated_duration",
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


# =========================================
# SERVICE CATEGORY ADMIN
# =========================================

@admin.register(ServiceCategory)
class ServiceCategoryAdmin(ReadOnlyAdmin):

    list_display = (
        "name",
        "is_active",
        "created_at"
    )

    list_filter = ("is_active",)

    search_fields = ("name",)


# =========================================
# VEHICLE ADMIN
# =========================================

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


# =========================================
# TIME SLOT ADMIN
# =========================================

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


# =========================================
# BOOKING ADMIN
# =========================================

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


# =========================================
# PAYMENT ADMIN
# =========================================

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


# =========================================
# REVIEW ADMIN
# =========================================

@admin.register(Review)
class ReviewAdmin(ReadOnlyAdmin):

    list_display = (
        "id",
        "booking",
        "rating",
        "is_visible",
        "created_at"
    )


# =========================================
# DISPUTE ADMIN
# =========================================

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


# =========================================
# OTHER TRANSACTIONAL MODELS
# =========================================

admin.site.register(
    ServiceStatusHistory,
    ReadOnlyAdmin
)

admin.site.register(
    Invoice,
    ReadOnlyAdmin
)

admin.site.register(
    Notification,
    ReadOnlyAdmin
)

admin.site.register(
    Message,
    ReadOnlyAdmin
)