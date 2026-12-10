from django.core.paginator import Paginator

from django.shortcuts import (
    render,
    get_object_or_404
)

from django.urls import reverse

from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from .forms import ServiceCategoryForm
from .search_forms import ServiceSearchForm

from .selectors import (
    public_services,
    public_categories
)

from .discovery import (
    search_services,
    public_garages,
    with_service_metrics,
    garage_metrics
)


PAGE_SIZE = 12


# =========================================
# MAP DATA HELPERS
# =========================================

def garage_marker(garage):

    if not garage.has_coordinates:

        return None

    return {
        "id": garage.pk,
        "name": garage.name,
        "city": garage.city,
        "latitude": float(garage.latitude),
        "longitude": float(garage.longitude),

        "url": reverse(
            "services:garage_detail",
            args=[garage.pk]
        )
    }


def service_map_markers(services):

    markers = {}

    for service in services:

        garage = service.garage

        if garage.pk in markers:

            markers[garage.pk]["service_count"] += 1

            continue

        marker = garage_marker(garage)

        if marker is None:

            continue

        marker["service_count"] = 1

        marker["distance"] = (
            round(service.distance_km, 2)
            if service.distance_km is not None
            else None
        )

        markers[garage.pk] = marker

    return list(markers.values())


def map_page_response(request, template, context):

    response = render(
        request,
        template,
        context
    )

    # Allow external map tiles to receive the site origin,
    # without exposing the full location query string.

    response["Referrer-Policy"] = (
        "strict-origin-when-cross-origin"
    )

    return response


# =========================================
# ADVANCED SERVICE CATALOG
# =========================================

@never_cache
@require_safe
def service_catalog(request):

    form = ServiceSearchForm(
        request.GET
    )

    filters_valid = form.is_valid()

    if filters_valid:

        services = search_services(
            form.cleaned_data
        )

    else:

        # Do not silently ignore invalid filters.

        services = public_services().none()

    paginator = Paginator(
        services,
        PAGE_SIZE
    )

    page_obj = paginator.get_page(
        request.GET.get("page")
    )

    # Evaluate only the current page.

    page_obj.object_list = list(
        page_obj.object_list
    )

    # Keep validated filter parameters for pagination.

    query_params = request.GET.copy()

    for key in list(query_params.keys()):

        if key not in form.fields:

            query_params.pop(key, None)

    querystring = (
        query_params.urlencode()
        if filters_valid
        else ""
    )

    markers = service_map_markers(
        page_obj.object_list
    )

    context = {

        "form": form,

        "page_obj": page_obj,

        "categories": public_categories(),

        "querystring": querystring,

        "map_markers": markers,

        "filters_valid": filters_valid,

        "show_metrics": True,

        "has_search_location": (
            filters_valid
            and form.cleaned_data.get("latitude") is not None
            and form.cleaned_data.get("longitude") is not None
        )
    }

    return map_page_response(
        request,
        "services/catalog.html",
        context
    )


# =========================================
# PUBLIC SERVICE DETAIL
# =========================================

@never_cache
@require_safe
def public_service_detail(request, pk):

    service = get_object_or_404(
        with_service_metrics(
            public_services()
        ),
        pk=pk
    )

    return render(
        request,
        "services/public_service_detail.html",
        {
            "service": service
        }
    )


# =========================================
# PUBLIC GARAGE DETAIL
# =========================================

@never_cache
@require_safe
def public_garage_detail(request, pk):

    garage = get_object_or_404(
        public_garages(),
        pk=pk
    )

    services = with_service_metrics(
        public_services().filter(
            garage=garage
        )
    )

    paginator = Paginator(
        services,
        PAGE_SIZE
    )

    page_obj = paginator.get_page(
        request.GET.get("page")
    )

    marker = garage_marker(garage)

    markers = (
        [marker]
        if marker is not None
        else []
    )

    context = {

        "garage": garage,

        "metrics": garage_metrics(garage),

        "page_obj": page_obj,

        "querystring": "",

        "map_markers": markers,

        "show_metrics": True

    }

    return map_page_response(
        request,
        "services/public_garage_detail.html",
        context
    )