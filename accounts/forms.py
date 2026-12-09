from django import forms
from django.contrib.auth.forms import (
    UserCreationForm,
    AuthenticationForm
)
from django.core.validators import RegexValidator

from .models import User


class RegistrationForm(UserCreationForm):

    first_name = forms.CharField(
        max_length=150,
        required=True
    )

    last_name = forms.CharField(
        max_length=150,
        required=False
    )

    email = forms.EmailField(
        required=True
    )

    phone = forms.CharField(
        max_length=15,
        required=True,
        validators=[
            RegexValidator(
                regex=r"^\+?[0-9]{10,15}\Z",
                message="Enter a valid phone number."
            )
        ]
    )

    class Meta:
        model = User

        fields = (
            "first_name",
            "last_name",
            "username",
            "email",
            "phone",
            "password1",
            "password2"
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        placeholders = {
            "first_name": "Enter first name",
            "last_name": "Enter last name",
            "username": "Choose a username",
            "email": "Enter email address",
            "phone": "Enter mobile number",
            "password1": "Create password",
            "password2": "Confirm password"
        }

        for name, field in self.fields.items():
            field.widget.attrs.update({
                "class": "form-control",
                "placeholder": placeholders.get(
                    name, ""
                )
            })

        self.fields["password1"].widget.attrs[
            "autocomplete"
        ] = "new-password"

        self.fields["password2"].widget.attrs[
            "autocomplete"
        ] = "new-password"

        self.fields["email"].widget.attrs[
            "autocomplete"
        ] = "email"

        self.fields["phone"].widget.attrs[
            "autocomplete"
        ] = "tel"

    def clean_email(self):

        email = self.cleaned_data["email"]

        return email.strip().lower()


class LoginForm(AuthenticationForm):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["username"].widget.attrs.update({
            "class": "form-control",
            "placeholder": "Enter username",
            "autocomplete": "username"
        })

        self.fields["password"].widget.attrs.update({
            "class": "form-control",
            "placeholder": "Enter password",
            "autocomplete": "current-password"
        })

    def confirm_login_allowed(self, user):

        super().confirm_login_allowed(user)

        if (
            user.role == User.Role.ADMIN
            and not user.is_staff
        ):
            raise forms.ValidationError(
                "This account is not authorized.",
                code="unauthorized"
            )