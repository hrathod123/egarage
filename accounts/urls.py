from django.urls import path

from . import views


app_name = "accounts"


urlpatterns = [

    path(
        "register/customer/",
        views.customer_register,
        name="customer_register"
    ),

    path(
        "register/provider/",
        views.provider_register,
        name="provider_register"
    ),

    path(
        "login/",
        views.UserLoginView.as_view(),
        name="login"
    ),

    path(
        "logout/",
        views.UserLogoutView.as_view(),
        name="logout"
    ),
]