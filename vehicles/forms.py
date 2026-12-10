import re

from django import forms
from django.utils import timezone

from .models import Vehicle


class VehicleForm(forms.ModelForm):

    class Meta:

        model = Vehicle

        fields = (
            "vehicle_type",
            "brand",
            "model_name",
            "registration_number",
            "manufacturing_year",
            "fuel_type"
        )

        labels = {
            "model_name": "Vehicle Model",
            "registration_number": "Registration Number",
            "manufacturing_year": "Manufacturing Year"
        }

        widgets = {
            "manufacturing_year": forms.NumberInput(
                attrs={"min": 1886}
            )
        }

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        placeholders = {
            "brand": "e.g. Hyundai",
            "model_name": "e.g. i20",
            "registration_number": "e.g. GJ01AB1234",
            "manufacturing_year": "e.g. 2022",
            "fuel_type": "e.g. Petrol"
        }

        for name, field in self.fields.items():

            field.widget.attrs.update({
                "class": "form-control",
                "placeholder": placeholders.get(name, "")
            })

        self.fields["manufacturing_year"].widget.attrs[
            "max"
        ] = timezone.localdate().year + 1

    def clean_registration_number(self):

        number = self.cleaned_data["registration_number"]

        number = re.sub(
            r"[\s-]+",
            "",
            number
        ).upper()

        if not re.fullmatch(r"[A-Z0-9]{2,30}", number):

            raise forms.ValidationError(
                "Enter a valid registration number "
                "using letters and numbers."
            )

        existing = Vehicle.objects.filter(
            registration_number__iexact=number
        )

        if self.instance.pk:

            existing = existing.exclude(
                pk=self.instance.pk
            )

        if existing.exists():

            raise forms.ValidationError(
                "This vehicle registration number "
                "is already registered."
            )

        return number

    def clean_manufacturing_year(self):

        year = self.cleaned_data.get(
            "manufacturing_year"
        )

        if year is not None:

            max_year = timezone.localdate().year + 1

            if not 1886 <= year <= max_year:

                raise forms.ValidationError(
                    f"Enter a year between 1886 and {max_year}."
                )

        return year

    def clean(self):

        cleaned_data = super().clean()

        if self.instance.pk and self.instance.bookings.exists():

            protected_fields = (
                "vehicle_type",
                "registration_number"
            )

            for field in protected_fields:

                if field in cleaned_data:

                    old_value = getattr(
                        self.instance,
                        field
                    )

                    if cleaned_data[field] != old_value:

                        self.add_error(
                            field,
                            "This field cannot be changed "
                            "after a booking has been created."
                        )

        return cleaned_data