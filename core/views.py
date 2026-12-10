from django.shortcuts import render, get_object_or_404

from services.selectors import (
    public_services,
    public_categories
)


def home(request, category_id=None):

    categories = public_categories()

    services = public_services()

    selected_category = None

    if category_id is not None:

        selected_category = get_object_or_404(
            categories,
            pk=category_id
        )

        services = services.filter(
            category=selected_category
        )

    return render(
        request,
        "core/home.html",
        {
            "categories": categories,
            "services": services[:6],
            "selected_category": selected_category
        }
    )