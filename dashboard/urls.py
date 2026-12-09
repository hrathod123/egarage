from django.urls import path

from . import views


app_name = "dashboard"


urlpatterns = [

    path(
        "",
        views.dashboard_home,
        name="home"
    ),

    path(
        "customer/",
        views.customer_dashboard,
        name="customer"
    ),

    path(
        "provider/",
        views.provider_dashboard,
        name="provider"
    ),

    path(
        "admin/",
        views.admin_dashboard,
        name="admin"
    ),
]