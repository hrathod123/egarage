from functools import wraps

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator

from django.db import IntegrityError, transaction

from django.http import HttpResponseBadRequest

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

from garages.models import Garage
from bookings.models import Booking

from .models import ServiceCategory, Service

from .forms import (
    ServiceCategoryForm,
    ServiceForm
)

from .selectors import (
    public_services,
    public_categories
)


# =========================================
# PUBLIC SERVICE CATALOG
# =========================================

@require_safe
def service_catalog(request):

    services = public_services()

    page_obj = Paginator(
        services, 12
    ).get_page(
        request.GET.get("page")
    )

    return render(
        request,
        "services/catalog.html",
        {
            "page_obj": page_obj,
            "categories": public_categories()
        }
    )


@require_safe
def service_detail(request, pk):

    service = get_object_or_404(
        public_services(),
        pk=pk
    )

    return render(
        request,
        "services/service_detail.html",
        {
            "service": service,
            "management": False
        }
    )


# =========================================
# SHARED SERVICE HELPERS
# =========================================

def has_active_bookings(service):

    return Booking.objects.filter(
        service=service,
        status__in=[
            Booking.Status.CONFIRMED,
            Booking.Status.IN_PROGRESS
        ]
    ).exists()


def lock_owned_service(user, pk):

    original = get_object_or_404(
        Service,
        pk=pk,
        garage__provider=user
    )

    garage = get_object_or_404(
        Garage.objects.select_for_update(),
        pk=original.garage_id,
        provider=user
    )

    service = get_object_or_404(
        Service.objects.select_for_update(),
        pk=pk,
        garage=garage
    )

    return garage, service


def save_provider_service(form, provider, garage):

    # Call inside an atomic transaction with garage locked.

    if (
        garage.provider_id != provider.pk
        or not garage.is_approved
        or not garage.is_active
    ):

        form.add_error(
            "garage",
            "This garage is not available for service listings."
        )

        return None

    category = ServiceCategory.objects.select_for_update().filter(
        pk=form.cleaned_data["category"].pk
    ).first()

    if category is None or not category.is_active:

        form.add_error(
            "category",
            "This category is no longer available."
        )

        return None

    existing = Service.objects.filter(
        garage=garage,
        category=category,
        name__iexact=form.cleaned_data["name"],
        vehicle_type=form.cleaned_data["vehicle_type"]
    )

    if form.instance.pk:

        existing = existing.exclude(
            pk=form.instance.pk
        )

    if existing.exists():

        form.add_error(
            "name",
            "This service already exists in your garage."
        )

        return None

    service = form.save(commit=False)

    service.garage = garage
    service.category = category

    service.save()

    return service


# =========================================
# PROVIDER SERVICE LIST
# =========================================

@role_required(User.Role.SERVICE_PROVIDER)
@never_cache
@require_safe
def provider_service_list(request):

    services = Service.objects.filter(
        garage__provider=request.user
    ).select_related(
        "garage",
        "category"
    ).order_by(
        "-is_active",
        "-created_at"
    )

    return render(
        request,
        "services/provider_list.html",
        {
            "services": services,
            "active_count": services.filter(
                is_active=True
            ).count(),
            "inactive_count": services.filter(
                is_active=False
            ).count()
        }
    )


# =========================================
# PROVIDER SERVICE CREATE
# =========================================

@role_required(User.Role.SERVICE_PROVIDER)
@never_cache
@require_http_methods(["GET", "POST"])
def provider_service_create(request):

    form = ServiceForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None,
        provider=request.user
    )

    if request.method == "POST" and form.is_valid():

        with transaction.atomic():

            garage = get_object_or_404(
                Garage.objects.select_for_update(),
                pk=form.cleaned_data["garage"].pk,
                provider=request.user
            )

            service = save_provider_service(
                form,
                request.user,
                garage
            )

            if service is not None:

                messages.success(
                    request,
                    "Service created successfully."
                )

                return redirect(
                    "services:provider_detail",
                    pk=service.pk
                )

    return render(
        request,
        "services/service_form.html",
        {
            "form": form,
            "page_title": "Add New Service",
            "button_text": "Publish Service"
        }
    )


# =========================================
# PROVIDER SERVICE DETAIL
# =========================================

@role_required(User.Role.SERVICE_PROVIDER)
@never_cache
@require_safe
def provider_service_detail(request, pk):

    service = get_object_or_404(
        Service.objects.select_related(
            "garage",
            "category"
        ),
        pk=pk,
        garage__provider=request.user
    )

    return render(
        request,
        "services/service_detail.html",
        {
            "service": service,

            "management": True,

            "is_public": public_services().filter(
                pk=service.pk
            ).exists()
        }
    )


# =========================================
# PROVIDER SERVICE UPDATE
# =========================================

@role_required(User.Role.SERVICE_PROVIDER)
@never_cache
@require_http_methods(["GET", "POST"])
def provider_service_update(request, pk):

    if request.method == "POST":

        with transaction.atomic():

            garage, service = lock_owned_service(
                request.user, pk
            )

            old_vehicle_type = service.vehicle_type

            form = ServiceForm(
                request.POST,
                request.FILES,
                instance=service,
                provider=request.user
            )

            if form.is_valid():

                if has_active_bookings(service):

                    form.add_error(
                        None,
                        "Services with active bookings "
                        "cannot be edited."
                    )

                elif (
                    form.cleaned_data["vehicle_type"]
                    != old_vehicle_type
                    and service.bookings.exists()
                ):

                    form.add_error(
                        "vehicle_type",
                        "Vehicle type cannot change "
                        "after a booking has been created."
                    )

                else:

                    updated_service = save_provider_service(
                        form,
                        request.user,
                        garage
                    )

                    if updated_service is not None:

                        messages.success(
                            request,
                            "Service updated successfully."
                        )

                        return redirect(
                            "services:provider_detail",
                            pk=service.pk
                        )

    else:

        service = get_object_or_404(
            Service,
            pk=pk,
            garage__provider=request.user
        )

        form = ServiceForm(
            instance=service,
            provider=request.user
        )

    return render(
        request,
        "services/service_form.html",
        {
            "form": form,
            "service": service,
            "page_title": "Edit Service",
            "button_text": "Save Changes"
        }
    )


# =========================================
# SERVICE ACTIVATE / DEACTIVATE
# =========================================

@role_required(User.Role.SERVICE_PROVIDER)
@never_cache
@require_POST
def provider_service_status(request, pk):

    action = request.POST.get("action")

    if action not in {"activate", "deactivate"}:

        return HttpResponseBadRequest(
            "Invalid service action."
        )

    with transaction.atomic():

        garage, service = lock_owned_service(
            request.user, pk
        )

        if action == "deactivate":

            if has_active_bookings(service):

                messages.error(
                    request,
                    "Service cannot be deactivated "
                    "while it has active bookings."
                )

                return redirect(
                    "services:provider_detail",
                    pk=pk
                )

            service.is_active = False

        else:

            category = get_object_or_404(
                ServiceCategory.objects.select_for_update(),
                pk=service.category_id
            )

            if (
                not garage.is_active
                or not garage.is_approved
                or not category.is_active
            ):

                messages.error(
                    request,
                    "The garage and service category "
                    "must be active and approved where required."
                )

                return redirect(
                    "services:provider_detail",
                    pk=pk
                )

            service.is_active = True

        service.save(
            update_fields=[
                "is_active",
                "updated_at"
            ]
        )

    messages.success(
        request,
        "Service status updated successfully."
    )

    return redirect(
        "services:provider_detail",
        pk=pk
    )


# =========================================
# ADMIN CATEGORY AUTHORIZATION
# =========================================

def category_manager_required(view_func):

    @role_required(User.Role.ADMIN)
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):

        permissions = [
            "services.view_servicecategory",
            "services.add_servicecategory",
            "services.change_servicecategory"
        ]

        if not request.user.has_perms(permissions):

            raise PermissionDenied

        return view_func(
            request,
            *args,
            **kwargs
        )

    return wrapper


# =========================================
# ADMIN CATEGORY LIST
# =========================================

@category_manager_required
@never_cache
@require_safe
def category_list(request):

    categories = ServiceCategory.objects.all().order_by(
        "-is_active",
        "name"
    )

    return render(
        request,
        "services/category_list.html",
        {"categories": categories}
    )


def save_category(form):

    try:

        with transaction.atomic():

            return form.save()

    except IntegrityError:

        existing = ServiceCategory.objects.filter(
            name__iexact=form.cleaned_data["name"]
        )

        if form.instance.pk:

            existing = existing.exclude(
                pk=form.instance.pk
            )

        if existing.exists():

            form.add_error(
                "name",
                "This service category already exists."
            )

            return None

        raise


# =========================================
# ADMIN CATEGORY CREATE
# =========================================

@category_manager_required
@never_cache
@require_http_methods(["GET", "POST"])
def category_create(request):

    form = ServiceCategoryForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None
    )

    if request.method == "POST" and form.is_valid():

        category = save_category(form)

        if category is not None:

            messages.success(
                request,
                "Service category created successfully."
            )

            return redirect(
                "services:category_list"
            )

    return render(
        request,
        "services/category_form.html",
        {
            "form": form,
            "page_title": "Create Service Category"
        }
    )


# =========================================
# ADMIN CATEGORY UPDATE
# =========================================

@category_manager_required
@never_cache
@require_http_methods(["GET", "POST"])
def category_update(request, pk):

    if request.method == "POST":

        with transaction.atomic():

            category = get_object_or_404(
                ServiceCategory.objects.select_for_update(),
                pk=pk
            )

            form = ServiceCategoryForm(
                request.POST,
                request.FILES,
                instance=category
            )

            if form.is_valid():

                updated_category = save_category(form)

                if updated_category is not None:

                    messages.success(
                        request,
                        "Service category updated successfully."
                    )

                    return redirect(
                        "services:category_list"
                    )

    else:

        category = get_object_or_404(
            ServiceCategory,
            pk=pk
        )

        form = ServiceCategoryForm(
            instance=category
        )

    return render(
        request,
        "services/category_form.html",
        {
            "form": form,
            "page_title": "Edit Service Category"
        }
    )


# =========================================
# ADMIN CATEGORY ACTIVATE / DEACTIVATE
# =========================================

@category_manager_required
@never_cache
@require_POST
def category_status(request, pk):

    action = request.POST.get("action")

    if action not in {"activate", "deactivate"}:

        return HttpResponseBadRequest(
            "Invalid category action."
        )

    with transaction.atomic():

        category = get_object_or_404(
            ServiceCategory.objects.select_for_update(),
            pk=pk
        )

        category.is_active = (
            action == "activate"
        )

        category.save(
            update_fields=["is_active"]
        )

    messages.success(
        request,
        "Category status updated successfully."
    )

    return redirect(
        "services:category_list"
    )