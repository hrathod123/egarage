from django.contrib import messages
from django.shortcuts import render, redirect

from django.views.decorators.cache import never_cache

from django.views.decorators.http import (
    require_safe,
    require_http_methods
)

from .models import User
from .decorators import role_required
from .profile_forms import CustomerProfileForm

from vehicles.models import Vehicle
from bookings.models import Booking


@role_required(User.Role.CUSTOMER)
@never_cache
@require_safe
def customer_profile(request):

    context = {
        "vehicle_count": Vehicle.objects.filter(
            owner=request.user,
            is_active=True
        ).count(),

        "booking_count": Booking.objects.filter(
            customer=request.user
        ).count()
    }

    return render(
        request,
        "accounts/profile.html",
        context
    )


@role_required(User.Role.CUSTOMER)
@never_cache
@require_http_methods(["GET", "POST"])
def edit_customer_profile(request):

    form = CustomerProfileForm(
        request.POST if request.method == "POST" else None,
        instance=request.user
    )

    if request.method == "POST" and form.is_valid():

        customer = form.save(commit=False)

        customer.save(
            update_fields=[
                "first_name",
                "last_name",
                "email",
                "phone",
                "updated_at"
            ]
        )

        messages.success(
            request,
            "Your profile has been updated successfully."
        )

        return redirect("accounts:profile")

    return render(
        request,
        "accounts/profile_edit.html",
        {"form": form}
    )