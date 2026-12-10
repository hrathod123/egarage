from decimal import Decimal

from django import forms

from .models import Service, ServiceCategory


class ServiceSearchForm(forms.Form):

    SORT_CHOICES = [
        ("name", "Service name (A-Z)"),
        ("price_low", "Price: Low to High"),
        ("price_high", "Price: High to Low"),
        ("rating", "Highest Rated"),
        ("popular", "Most Popular"),
        ("nearest", "Nearest First"),
        ("newest", "Newest First"),
    ]

    q = forms.CharField(
        label="Search Services",
        required=False,
        max_length=150,
        widget=forms.TextInput(
            attrs={
                "placeholder":
                    "Service, garage or keyword"
            }
        )
    )

    location = forms.CharField(
        label="City or Location",
        required=False,
        max_length=100,
        widget=forms.TextInput(
            attrs={
                "placeholder":
                    "e.g. Ahmedabad or 380001"
            }
        )
    )

    vehicle_type = forms.ChoiceField(
        label="Vehicle Type",
        required=False,
        choices=[]
    )

    category = forms.ModelChoiceField(
        label="Service Category",
        queryset=ServiceCategory.objects.none(),
        required=False,
        empty_label="All Categories"
    )

    min_price = forms.DecimalField(
        label="Minimum Price (₹)",
        required=False,
        min_value=Decimal("0.00"),
        max_digits=10,
        decimal_places=2,
        widget=forms.NumberInput(
            attrs={
                "placeholder": "0",
                "min": 0,
                "step": "0.01"
            }
        )
    )

    max_price = forms.DecimalField(
        label="Maximum Price (₹)",
        required=False,
        min_value=Decimal("0.00"),
        max_digits=10,
        decimal_places=2,
        widget=forms.NumberInput(
            attrs={
                "placeholder": "5000",
                "min": 0,
                "step": "0.01"
            }
        )
    )

    sort = forms.ChoiceField(
        label="Sort By",
        required=False,
        choices=SORT_CHOICES,
        initial="name"
    )

    latitude = forms.DecimalField(
        label="Your Latitude",
        required=False,
        min_value=Decimal("-90"),
        max_value=Decimal("90"),
        max_digits=9,
        decimal_places=6,
        widget=forms.NumberInput(
            attrs={
                "placeholder": "Latitude",
                "step": "0.000001"
            }
        )
    )

    longitude = forms.DecimalField(
        label="Your Longitude",
        required=False,
        min_value=Decimal("-180"),
        max_value=Decimal("180"),
        max_digits=9,
        decimal_places=6,
        widget=forms.NumberInput(
            attrs={
                "placeholder": "Longitude",
                "step": "0.000001"
            }
        )
    )

    radius = forms.IntegerField(
        label="Search Radius (km)",
        required=False,
        min_value=1,
        max_value=500,
        widget=forms.NumberInput(
            attrs={
                "placeholder": "e.g. 10",
                "min": 1,
                "max": 500
            }
        )
    )

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        vehicle_choices = Service._meta.get_field(
            "vehicle_type"
        ).choices

        self.fields["vehicle_type"].choices = [
            ("", "All Vehicle Types"),
            *vehicle_choices
        ]

        self.fields["category"].queryset = (
            ServiceCategory.objects.filter(
                is_active=True
            ).order_by("name")
        )

        for field in self.fields.values():

            field.widget.attrs["class"] = "form-control"

    def clean(self):

        cleaned_data = super().clean()

        min_price = cleaned_data.get("min_price")
        max_price = cleaned_data.get("max_price")

        latitude = cleaned_data.get("latitude")
        longitude = cleaned_data.get("longitude")

        radius = cleaned_data.get("radius")

        sort = cleaned_data.get("sort") or "name"

        if (
            min_price is not None
            and max_price is not None
            and min_price > max_price
        ):

            self.add_error(
                "max_price",
                "Maximum price cannot be lower "
                "than minimum price."
            )

        if (
            (latitude is None)
            != (longitude is None)
        ):

            raise forms.ValidationError(
                "Enter both latitude and longitude."
            )

        if (
            sort == "nearest"
            or radius is not None
        ):

            if latitude is None or longitude is None:

                raise forms.ValidationError(
                    "Location coordinates are required "
                    "for nearest sorting or radius filtering."
                )

        cleaned_data["sort"] = sort

        return cleaned_data