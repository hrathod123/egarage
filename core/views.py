from django.shortcuts import render, get_object_or_404
from django.db.models import Count, Q

from services.models import ServiceCategory, Service


def home(request, category_id=None):

    categories = ServiceCategory.objects.filter(
        is_active=True
    ).annotate(
        service_count=Count(
            "services",
            filter=Q(
                services__is_active=True,
                services__garage__is_active=True,
                services__garage__is_approved=True,
                services__garage__provider__is_active=True,
                services__garage__provider__role="service_provider"
            )
        )
    ).order_by("name")

    services = Service.objects.filter(
        is_active=True,
        category__is_active=True,
        garage__is_active=True,
        garage__is_approved=True,
        garage__provider__is_active=True,
        garage__provider__role="service_provider"
    ).select_related(
        "garage",
        "category"
    ).order_by("name", "pk")

    selected_category = None

    if category_id is not None:

        selected_category = get_object_or_404(
            categories,
            pk=category_id
        )

        services = services.filter(
            category=selected_category
        )

    context = {
        "categories": categories,
        "services": services[:6],
        "selected_category": selected_category
    }

    return render(
        request,
        "core/home.html",
        context
    )