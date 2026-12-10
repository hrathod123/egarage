from django.contrib import messages
from django.db import IntegrityError, transaction
from django.shortcuts import (
    render,
    redirect,
    get_object_or_404
)

from django.views.decorators.cache import never_cache

from django.views.decorators.http import (
    require_safe,
    require_POST,
    require_http_methods
)

from accounts.models import User
from accounts.decorators import role_required
from bookings.models import Booking

from .models import Vehicle
from .forms import VehicleForm


def save_vehicle(form):

    try:

        with transaction.atomic():

            return form.save()

    except IntegrityError:

        number = form.cleaned_data.get(
            "registration_number"
        )

        existing = Vehicle.objects.filter(
            registration_number__iexact=number
        )

        if form.instance.pk:

            existing = existing.exclude(
                pk=form.instance.pk
            )

        if existing.exists():

            form.add_error(
                "registration_number",
                "This registration number is already registered."
            )

            return None

        raise


# READ - Vehicle list

@role_required(User.Role.CUSTOMER)
@never_cache
@require_safe
def vehicle_list(request):

    vehicles = Vehicle.objects.filter(
        owner=request.user
    ).order_by(
        "-is_active",
        "-created_at"
    )

    context = {
        "vehicles": vehicles,
        "active_count": vehicles.filter(
            is_active=True
        ).count(),

        "inactive_count": vehicles.filter(
            is_active=False
        ).count()
    }

    return render(
        request,
        "vehicles/vehicle_list.html",
        context
    )


# CREATE - Add vehicle

@role_required(User.Role.CUSTOMER)
@never_cache
@require_http_methods(["GET", "POST"])
def vehicle_create(request):

    vehicle = Vehicle(
        owner=request.user
    )

    form = VehicleForm(
        request.POST if request.method == "POST" else None,
        instance=vehicle
    )

    if request.method == "POST" and form.is_valid():

        vehicle = save_vehicle(form)

        if vehicle is not None:

            messages.success(
                request,
                "Vehicle added successfully."
            )

            return redirect(
                "vehicles:detail",
                pk=vehicle.pk
            )

    return render(
        request,
        "vehicles/vehicle_form.html",
        {
            "form": form,
            "page_title": "Add New Vehicle",
            "button_text": "Add Vehicle"
        }
    )


# READ - Vehicle details

@role_required(User.Role.CUSTOMER)
@never_cache
@require_safe
def vehicle_detail(request, pk):

    vehicle = get_object_or_404(
        Vehicle,
        pk=pk,
        owner=request.user
    )

    return render(
        request,
        "vehicles/vehicle_detail.html",
        {"vehicle": vehicle}
    )


# UPDATE - Edit vehicle

@role_required(User.Role.CUSTOMER)
@never_cache
@require_http_methods(["GET", "POST"])
def vehicle_update(request, pk):

    if request.method == "POST":

        with transaction.atomic():

            vehicle = get_object_or_404(
                Vehicle.objects.select_for_update(),
                pk=pk,
                owner=request.user
            )

            form = VehicleForm(
                request.POST,
                instance=vehicle
            )

            if form.is_valid():

                updated_vehicle = save_vehicle(form)

                if updated_vehicle is not None:

                    messages.success(
                        request,
                        "Vehicle updated successfully."
                    )

                    return redirect(
                        "vehicles:detail",
                        pk=vehicle.pk
                    )

    else:

        vehicle = get_object_or_404(
            Vehicle,
            pk=pk,
            owner=request.user
        )

        form = VehicleForm(instance=vehicle)

    return render(
        request,
        "vehicles/vehicle_form.html",
        {
            "form": form,
            "vehicle": vehicle,
            "page_title": "Edit Vehicle",
            "button_text": "Save Changes"
        }
    )


# DELETE - Soft delete vehicle

@role_required(User.Role.CUSTOMER)
@never_cache
@require_POST
def vehicle_deactivate(request, pk):

    with transaction.atomic():

        vehicle = get_object_or_404(
            Vehicle.objects.select_for_update(),
            pk=pk,
            owner=request.user
        )

        active_bookings = Booking.objects.filter(
            vehicle=vehicle,
            status__in=[
                Booking.Status.CONFIRMED,
                Booking.Status.IN_PROGRESS
            ]
        ).exists()

        if active_bookings:

            messages.error(
                request,
                "Vehicle cannot be deactivated while "
                "it has an active booking."
            )

            return redirect(
                "vehicles:detail",
                pk=vehicle.pk
            )

        vehicle.is_active = False

        vehicle.save(
            update_fields=[
                "is_active",
                "updated_at"
            ]
        )

    messages.success(
        request,
        "Vehicle deactivated successfully."
    )

    return redirect("vehicles:list")


# RESTORE - Reactivate vehicle

@role_required(User.Role.CUSTOMER)
@never_cache
@require_POST
def vehicle_restore(request, pk):

    with transaction.atomic():

        vehicle = get_object_or_404(
            Vehicle.objects.select_for_update(),
            pk=pk,
            owner=request.user
        )

        vehicle.is_active = True

        vehicle.save(
            update_fields=[
                "is_active",
                "updated_at"
            ]
        )

    messages.success(
        request,
        "Vehicle restored successfully."
    )

    return redirect(
        "vehicles:detail",
        pk=vehicle.pk
    )