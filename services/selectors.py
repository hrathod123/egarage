from django.db.models import Count, Q

from accounts.models import User

from .models import Service, ServiceCategory


def public_services():

    return Service.objects.filter(
        is_active=True,
        category__is_active=True,
        garage__is_active=True,
        garage__is_approved=True,
        garage__provider__is_active=True,
        garage__provider__role=User.Role.SERVICE_PROVIDER
    ).select_related(
        "garage",
        "category"
    ).order_by(
        "name",
        "pk"
    )


def public_categories():

    return ServiceCategory.objects.filter(
        is_active=True
    ).annotate(
        service_count=Count(
            "services",
            filter=Q(
                services__is_active=True,
                services__garage__is_active=True,
                services__garage__is_approved=True,
                services__garage__provider__is_active=True,
                services__garage__provider__role=(
                    User.Role.SERVICE_PROVIDER
                )
            )
        )
    ).order_by("name")