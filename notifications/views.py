from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import (
    render,
    redirect,
    get_object_or_404
)
from django.views.decorators.cache import never_cache
from django.views.decorators.http import (
    require_safe,
    require_POST
)

from .models import Notification


@login_required
@never_cache
@require_safe
def notification_list(request):

    notifications = Notification.objects.filter(
        user=request.user
    ).order_by("-created_at", "-pk")

    unread_count = notifications.filter(
        is_read=False
    ).count()

    page_obj = Paginator(
        notifications, 20
    ).get_page(request.GET.get("page"))

    return render(
        request,
        "notifications/notification_list.html",
        {
            "page_obj": page_obj,
            "unread_count": unread_count
        }
    )


@login_required
@never_cache
@require_POST
def mark_read(request, pk):

    notification = get_object_or_404(
        Notification,
        pk=pk,
        user=request.user
    )

    notification.is_read = True
    notification.save(update_fields=["is_read"])

    return redirect("notifications:list")


@login_required
@never_cache
@require_POST
def mark_all_read(request):

    Notification.objects.filter(
        user=request.user,
        is_read=False
    ).update(is_read=True)

    messages.success(
        request,
        "All notifications marked as read."
    )

    return redirect("notifications:list")