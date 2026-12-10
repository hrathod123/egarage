from django.contrib import messages
from django.db import transaction
from django.core.exceptions import PermissionDenied

from django.shortcuts import (
    render,
    redirect,
    get_object_or_404
)

from django.utils import timezone

from django.views.decorators.cache import never_cache

from django.views.decorators.http import (
    require_safe,
    require_POST,
    require_http_methods
)

from accounts.models import User
from accounts.decorators import role_required

from bookings.models import Booking

from .models import Garage

from .forms import (
    GarageForm,
    GarageReviewForm,
    ProviderProfileForm
)


# =========================================
# PROVIDER PROFILE
# =========================================

@role_required(User.Role.SERVICE_PROVIDER)
@never_cache
@require_safe
def provider_profile(request):

    garages = Garage.objects.filter(
        provider=request.user
    )

    return render(
        request,
        "garages/provider_profile.html",
        {
            "garage_count": garages.count(),

            "approved_count": garages.filter(
                is_approved=True,
                is_active=True
            ).count()
        }
    )


@role_required(User.Role.SERVICE_PROVIDER)
@never_cache
@require_http_methods(["GET", "POST"])
def provider_profile_edit(request):

    provider = User.objects.get(
        pk=request.user.pk
    )

    form = ProviderProfileForm(
        request.POST if request.method == "POST" else None,
        instance=provider
    )

    if request.method == "POST" and form.is_valid():

        provider = form.save(commit=False)

        provider.save(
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
            "Provider profile updated successfully."
        )

        return redirect("garages:profile")

    return render(
        request,
        "garages/provider_profile.html",
        {"form": form}
    )


# =========================================
# GARAGE LIST
# =========================================

@role_required(User.Role.SERVICE_PROVIDER)
@never_cache
@require_safe
def garage_list(request):

    garages = Garage.objects.filter(
        provider=request.user
    ).order_by(
        "-is_active",
        "-created_at"
    )

    return render(
        request,
        "garages/garage_list.html",
        {"garages": garages}
    )


# =========================================
# GARAGE REGISTRATION
# =========================================

@role_required(User.Role.SERVICE_PROVIDER)
@never_cache
@require_http_methods(["GET", "POST"])
def garage_create(request):

    garage = Garage(
        provider=request.user
    )

    form = GarageForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None,
        instance=garage
    )

    if request.method == "POST" and form.is_valid():

        garage = form.save(commit=False)

        garage.provider = request.user

        garage.is_active = True

        garage.reset_approval()

        garage.save()

        messages.success(
            request,
            "Garage registered successfully. "
            "Your application is pending admin approval."
        )

        return redirect(
            "garages:detail",
            pk=garage.pk
        )

    return render(
        request,
        "garages/garage_form.html",
        {
            "form": form,
            "page_title": "Register New Garage",
            "button_text": "Register Garage"
        }
    )


# =========================================
# GARAGE DETAILS
# =========================================

@role_required(User.Role.SERVICE_PROVIDER)
@never_cache
@require_safe
def garage_detail(request, pk):

    garage = get_object_or_404(
        Garage,
        pk=pk,
        provider=request.user
    )

    return render(
        request,
        "garages/garage_detail.html",
        {"garage": garage}
    )


# =========================================
# GARAGE UPDATE
# =========================================

@role_required(User.Role.SERVICE_PROVIDER)
@never_cache
@require_http_methods(["GET", "POST"])
def garage_update(request, pk):

    if request.method == "POST":

        with transaction.atomic():

            garage = get_object_or_404(
                Garage.objects.select_for_update(),
                pk=pk,
                provider=request.user
            )

            form = GarageForm(
                request.POST,
                request.FILES,
                instance=garage
            )

            if form.is_valid():

                if form.has_changed():

                    garage = form.save(commit=False)

                    garage.reset_approval()

                    garage.save()

                    messages.success(
                        request,
                        "Garage updated successfully. "
                        "Admin approval is required again."
                    )

                else:

                    messages.info(
                        request,
                        "No changes were made."
                    )

                return redirect(
                    "garages:detail",
                    pk=garage.pk
                )

    else:

        garage = get_object_or_404(
            Garage,
            pk=pk,
            provider=request.user
        )

        form = GarageForm(instance=garage)

    return render(
        request,
        "garages/garage_form.html",
        {
            "form": form,
            "garage": garage,
            "page_title": "Edit Garage",
            "button_text": "Save Changes"
        }
    )


# =========================================
# GARAGE SOFT DELETE
# =========================================

@role_required(User.Role.SERVICE_PROVIDER)
@never_cache
@require_POST
def garage_deactivate(request, pk):

    with transaction.atomic():

        garage = get_object_or_404(
            Garage.objects.select_for_update(),
            pk=pk,
            provider=request.user
        )

        active_bookings = Booking.objects.filter(
            service__garage=garage,
            status__in=[
                Booking.Status.CONFIRMED,
                Booking.Status.IN_PROGRESS
            ]
        ).exists()

        if active_bookings:

            messages.error(
                request,
                "Garage cannot be deactivated while "
                "it has active service bookings."
            )

            return redirect(
                "garages:detail",
                pk=garage.pk
            )

        garage.is_active = False

        garage.reset_approval()

        garage.save()

    messages.success(
        request,
        "Garage deactivated successfully."
    )

    return redirect("garages:list")


# =========================================
# GARAGE RESTORE
# =========================================

@role_required(User.Role.SERVICE_PROVIDER)
@never_cache
@require_POST
def garage_restore(request, pk):

    with transaction.atomic():

        garage = get_object_or_404(
            Garage.objects.select_for_update(),
            pk=pk,
            provider=request.user
        )

        if not garage.is_active:

            garage.is_active = True

            garage.reset_approval()

            garage.save()

            messages.success(
                request,
                "Garage restored. Waiting for admin approval."
            )

    return redirect(
        "garages:detail",
        pk=garage.pk
    )


# =========================================
# ADMIN GARAGE REVIEW
# =========================================

def check_review_permission(user):

    if not user.has_perm("garages.change_garage"):

        raise PermissionDenied


@role_required(User.Role.ADMIN)
@never_cache
@require_safe
def garage_review_list(request):

    check_review_permission(request.user)

    selected_status = request.GET.get(
        "status", "pending"
    )

    garages = Garage.objects.select_related(
        "provider",
        "reviewed_by"
    ).order_by("-updated_at")

    if selected_status == "pending":

        garages = garages.filter(
            is_active=True,
            is_approved=False,
            rejection_reason=""
        )

    elif selected_status == "approved":

        garages = garages.filter(
            is_active=True,
            is_approved=True
        )

    elif selected_status == "rejected":

        garages = garages.filter(
            is_active=True,
            is_approved=False
        ).exclude(
            rejection_reason=""
        )

    elif selected_status == "inactive":

        garages = garages.filter(
            is_active=False
        )

    else:

        selected_status = "all"

    filters = [
        ("pending", "Pending"),
        ("approved", "Approved"),
        ("rejected", "Rejected"),
        ("inactive", "Inactive"),
        ("all", "All Garages")
    ]

    return render(
        request,
        "garages/review_list.html",
        {
            "garages": garages,
            "filters": filters,
            "selected_status": selected_status
        }
    )


@role_required(User.Role.ADMIN)
@never_cache
@require_http_methods(["GET", "POST"])
def garage_review_detail(request, pk):

    check_review_permission(request.user)

    if request.method == "POST":

        with transaction.atomic():

            garage = get_object_or_404(
                Garage.objects.select_for_update(),
                pk=pk
            )

            form = GarageReviewForm(request.POST)

            if form.is_valid():

                if (
                    form.cleaned_data["version"]
                    != garage.updated_at.isoformat()
                ):

                    messages.error(
                        request,
                        "Garage details have changed. "
                        "Please review the updated information."
                    )

                    return redirect(
                        "garages:review_detail",
                        pk=garage.pk
                    )

                if not garage.is_active:

                    form.add_error(
                        None,
                        "Inactive garages cannot be reviewed."
                    )

                else:

                    decision = form.cleaned_data["decision"]

                    if decision == "approve":

                        garage.is_approved = True

                        garage.rejection_reason = ""

                    else:

                        garage.is_approved = False

                        garage.rejection_reason = (
                            form.cleaned_data["rejection_reason"]
                        )

                    garage.reviewed_by = request.user

                    garage.reviewed_at = timezone.now()

                    garage.full_clean()

                    garage.save()

                    messages.success(
                        request,
                        f"Garage {garage.approval_status.lower()} "
                        "successfully."
                    )

                    return redirect(
                        "garages:review_list"
                    )

    else:

        garage = get_object_or_404(
            Garage.objects.select_related(
                "provider",
                "reviewed_by"
            ),
            pk=pk
        )

        form = GarageReviewForm(
            initial={
                "version": garage.updated_at.isoformat()
            }
        )

    return render(
        request,
        "garages/review_detail.html",
        {
            "garage": garage,
            "form": form
        }
    )