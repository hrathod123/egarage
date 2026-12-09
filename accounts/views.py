from django.contrib import messages
from django.contrib.auth.views import LoginView, LogoutView
from django.shortcuts import render, redirect
from django.urls import reverse, reverse_lazy
from django.views.decorators.http import require_http_methods
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.cache import never_cache
from django.db import IntegrityError, transaction

from .forms import RegistrationForm, LoginForm
from .models import User


@sensitive_post_parameters("password1", "password2")
@never_cache
@require_http_methods(["GET", "POST"])
def register(request, role):

    if request.user.is_authenticated:
        return redirect("dashboard:home")

    allowed_roles = [
        User.Role.CUSTOMER,
        User.Role.SERVICE_PROVIDER
    ]

    if role not in allowed_roles:
        from django.core.exceptions import PermissionDenied
        raise PermissionDenied

    if request.method == "POST":

        form = RegistrationForm(request.POST)

        if form.is_valid():

            user = form.save(commit=False)

            # Role is assigned by the server.
            user.role = role

            # Public users cannot become administrators.
            user.is_staff = False
            user.is_superuser = False

            try:

                with transaction.atomic():
                    user.save()

            except IntegrityError:

                if User.objects.filter(
                    username=user.username
                ).exists():

                    form.add_error(
                        "username",
                        "This username is already registered."
                    )

                else:
                    raise

            else:

                messages.success(
                    request,
                    "Registration successful. Please log in."
                )

                return redirect("accounts:login")

    else:

        form = RegistrationForm()

    context = {
        "form": form,
        "role": role,
        "role_label": User.Role(role).label
    }

    return render(
        request,
        "accounts/register.html",
        context
    )


def customer_register(request):

    return register(
        request,
        User.Role.CUSTOMER
    )


def provider_register(request):

    return register(
        request,
        User.Role.SERVICE_PROVIDER
    )


class UserLoginView(LoginView):

    template_name = "accounts/login.html"

    authentication_form = LoginForm

    redirect_authenticated_user = True

    def get_success_url(self):

        return reverse("dashboard:home")


class UserLogoutView(LogoutView):

    next_page = reverse_lazy("accounts:login")