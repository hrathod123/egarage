from django.urls import path

from . import views, profile_views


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

    path(
        "profile/",
        profile_views.customer_profile,
        name="profile"
    ),

    path(
        "profile/edit/",
        profile_views.edit_customer_profile,
        name="profile_edit"
    ),

]