from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import render, redirect
from django.views.decorators.cache import never_cache

from accounts.models import User
from accounts.decorators import role_required

from vehicles.models import Vehicle
from garages.models import Garage
from services.models import Service
from bookings.models import Booking
from payments.models import Payment
from support.models import Dispute


# =========================================
# ROLE-BASED DASHBOARD REDIRECTION
# =========================================

@login_required
@never_cache
def dashboard_home(request):

    user = request.user

    if user.role == User.Role.ADMIN and user.is_staff:

        return redirect("dashboard:admin")

    if user.role == User.Role.SERVICE_PROVIDER:

        return redirect("dashboard:provider")

    if user.role == User.Role.CUSTOMER:

        return redirect("dashboard:customer")

    raise PermissionDenied


# =========================================
# CUSTOMER DASHBOARD
# =========================================

@role_required(User.Role.CUSTOMER)
@never_cache
def customer_dashboard(request):

    user = request.user

    bookings = Booking.objects.filter(
        customer=user
    )

    cards = [

        (
            "My Vehicles",
            Vehicle.objects.filter(
                owner=user
            ).count(),
            "Registered vehicles"
        ),

        (
            "Total Bookings",
            bookings.count(),
            "Your service bookings"
        ),

        (
            "Active Services",
            bookings.filter(
                status__in=[
                    Booking.Status.CONFIRMED,
                    Booking.Status.IN_PROGRESS
                ]
            ).count(),
            "Upcoming and ongoing services"
        ),

        (
            "Completed Services",
            bookings.filter(
                status=Booking.Status.COMPLETED
            ).count(),
            "Completed bookings"
        )

    ]

    return render(
        request,
        "dashboard/dashboard.html",
        {
            "dashboard_title":
                "Customer Dashboard",

            "dashboard_description":
                "Manage your vehicles and service bookings.",

            "cards": cards
        }
    )


# =========================================
# SERVICE PROVIDER DASHBOARD
# =========================================

@role_required(User.Role.SERVICE_PROVIDER)
@never_cache
def provider_dashboard(request):

    user = request.user

    garages = Garage.objects.filter(
        provider=user
    )

    services = Service.objects.filter(
        garage__provider=user
    )

    bookings = Booking.objects.filter(
        service__garage__provider=user
    )

    active_garages = garages.filter(
        is_active=True
    )

    cards = [

        (
            "My Garages",
            garages.count(),
            "Total registered garages"
        ),

        (
            "Approved Garages",
            active_garages.filter(
                is_approved=True
            ).count(),
            "Approved and active garages"
        ),

        (
            "Pending Approval",
            active_garages.filter(
                is_approved=False,
                rejection_reason=""
            ).count(),
            "Waiting for admin review"
        ),

        (
            "Rejected Garages",
            active_garages.filter(
                is_approved=False
            ).exclude(
                rejection_reason=""
            ).count(),
            "Applications requiring correction"
        ),

        (
            "Inactive Garages",
            garages.filter(
                is_active=False
            ).count(),
            "Deactivated garages"
        ),

        (
            "My Services",
            services.count(),
            "Listed vehicle services"
        ),

        (
            "Total Bookings",
            bookings.count(),
            "All customer bookings"
        ),

        (
            "Active Bookings",
            bookings.filter(
                status__in=[
                    Booking.Status.CONFIRMED,
                    Booking.Status.IN_PROGRESS
                ]
            ).count(),
            "Upcoming and ongoing services"
        )

    ]

    return render(
        request,
        "dashboard/dashboard.html",
        {
            "dashboard_title":
                "Service Provider Dashboard",

            "dashboard_description":
                "Manage your garages and grow your business.",

            "cards": cards
        }
    )


# =========================================
# ADMIN DASHBOARD
# =========================================

@role_required(User.Role.ADMIN)
@never_cache
def admin_dashboard(request):

    cards = [

        (
            "Total Customers",
            User.objects.filter(
                role=User.Role.CUSTOMER
            ).count(),
            "Registered customers"
        ),

        (
            "Service Providers",
            User.objects.filter(
                role=User.Role.SERVICE_PROVIDER
            ).count(),
            "Registered providers"
        ),

        (
            "Total Garages",
            Garage.objects.count(),
            "Platform garages"
        ),

        (
            "Approved Garages",
            Garage.objects.filter(
                is_approved=True,
                is_active=True
            ).count(),
            "Approved and active garages"
        ),

        (
            "Pending Garage Approvals",
            Garage.objects.filter(
                is_approved=False,
                is_active=True,
                rejection_reason=""
            ).count(),
            "Garages waiting for review"
        ),

        (
            "Rejected Garages",
            Garage.objects.filter(
                is_approved=False,
                is_active=True
            ).exclude(
                rejection_reason=""
            ).count(),
            "Rejected garage applications"
        ),

        (
            "Total Bookings",
            Booking.objects.count(),
            "Platform bookings"
        ),

        (
            "Successful Payments",
            Payment.objects.filter(
                status=Payment.Status.SUCCESS
            ).count(),
            "Verified transactions"
        ),

        (
            "Open Disputes",
            Dispute.objects.filter(
                status__in=[
                    Dispute.Status.OPEN,
                    Dispute.Status.UNDER_REVIEW
                ]
            ).count(),
            "Disputes requiring attention"
        )

    ]

    return render(
        request,
        "dashboard/dashboard.html",
        {
            "dashboard_title":
                "Admin Dashboard",

            "dashboard_description":
                "Monitor users, garages and platform activities.",

            "cards": cards
        }
    )