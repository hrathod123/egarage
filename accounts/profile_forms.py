from django import forms
from django.core.validators import RegexValidator

from .models import User


class CustomerProfileForm(forms.ModelForm):

    first_name = forms.CharField(
        max_length=150,
        required=True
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
            "email",
            "phone"
        )

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        placeholders = {
            "first_name": "Enter first name",
            "last_name": "Enter last name",
            "email": "Enter email address",
            "phone": "Enter mobile number"
        }

        for name, field in self.fields.items():

            field.widget.attrs.update({
                "class": "form-control",
                "placeholder": placeholders.get(name, "")
            })

        self.fields["email"].widget.attrs[
            "autocomplete"
        ] = "email"

        self.fields["phone"].widget.attrs[
            "autocomplete"
        ] = "tel"

    def clean_email(self):

        return self.cleaned_data["email"].strip().lower()