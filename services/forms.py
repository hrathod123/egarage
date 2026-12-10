from io import BytesIO

from PIL import Image, ImageOps

from django import forms
from django.core.files.uploadedfile import (
    UploadedFile,
    SimpleUploadedFile
)

from garages.models import Garage

from .models import ServiceCategory, Service


# =========================================
# SHARED IMAGE VALIDATION
# =========================================

def process_image(upload):

    if not isinstance(upload, UploadedFile):
        return upload

    if upload.size > 5 * 1024 * 1024:
        raise forms.ValidationError(
            "Image size cannot exceed 5 MB."
        )

    try:

        upload.seek(0)

        with Image.open(upload) as source:

            if source.format not in {
                "JPEG", "PNG", "WEBP"
            }:
                raise forms.ValidationError(
                    "Only JPG, PNG and WebP images are allowed."
                )

            if source.width > 4000 or source.height > 4000:
                raise forms.ValidationError(
                    "Image dimensions cannot exceed 4000 x 4000."
                )

            if getattr(source, "is_animated", False):
                raise forms.ValidationError(
                    "Animated images are not allowed."
                )

            image = ImageOps.exif_transpose(
                source
            ).convert("RGB")

            image.thumbnail((1600, 1600))

            output = BytesIO()

            image.save(
                output,
                format="JPEG",
                quality=85
            )

    except (
        OSError,
        ValueError,
        Image.DecompressionBombError
    ) as exc:

        raise forms.ValidationError(
            "Unable to process the uploaded image."
        ) from exc

    return SimpleUploadedFile(
        "service_image.jpg",
        output.getvalue(),
        content_type="image/jpeg"
    )


def configure_widgets(form):

    for field in form.fields.values():

        field.widget.attrs["class"] = "form-control"

    if "image" in form.fields:

        form.fields["image"].help_text = (
            "JPG, PNG or WebP. Maximum 5 MB "
            "and 4000 x 4000 pixels."
        )


# =========================================
# ADMIN SERVICE CATEGORY FORM
# =========================================

class ServiceCategoryForm(forms.ModelForm):

    class Meta:

        model = ServiceCategory

        fields = (
            "name",
            "description",
            "image"
        )

        widgets = {

            "name": forms.TextInput(
                attrs={
                    "placeholder": "e.g. General Maintenance"
                }
            ),

            "description": forms.Textarea(
                attrs={
                    "rows": 4,
                    "placeholder": "Describe this service category"
                }
            ),

            "image": forms.ClearableFileInput(
                attrs={
                    "accept": "image/jpeg,image/png,image/webp"
                }
            )

        }

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        configure_widgets(self)

    def clean_name(self):

        name = " ".join(
            self.cleaned_data["name"].split()
        )

        existing = ServiceCategory.objects.filter(
            name__iexact=name
        )

        if self.instance.pk:

            existing = existing.exclude(
                pk=self.instance.pk
            )

        if existing.exists():

            raise forms.ValidationError(
                "This service category already exists."
            )

        return name

    def clean_image(self):

        return process_image(
            self.cleaned_data.get("image")
        )


# =========================================
# PROVIDER SERVICE FORM
# =========================================

class ServiceForm(forms.ModelForm):

    class Meta:

        model = Service

        fields = (
            "garage",
            "category",
            "name",
            "description",
            "vehicle_type",
            "price",
            "estimated_duration",
            "image"
        )

        labels = {
            "price": "Service Price (₹)",
            "estimated_duration": "Estimated Duration (Minutes)"
        }

        widgets = {

            "name": forms.TextInput(
                attrs={
                    "placeholder": "e.g. General Car Servicing"
                }
            ),

            "description": forms.Textarea(
                attrs={
                    "rows": 5,
                    "placeholder": (
                        "Describe what is included in the service"
                    )
                }
            ),

            "price": forms.NumberInput(
                attrs={
                    "min": "0.01",
                    "step": "0.01"
                }
            ),

            "estimated_duration": forms.NumberInput(
                attrs={
                    "min": 1,
                    "max": 10080
                }
            ),

            "image": forms.ClearableFileInput(
                attrs={
                    "accept": "image/jpeg,image/png,image/webp"
                }
            )

        }

    def __init__(self, *args, provider, **kwargs):

        super().__init__(*args, **kwargs)

        self.provider = provider

        approved_garages = Garage.objects.filter(
            provider=provider,
            is_approved=True,
            is_active=True
        ).order_by("name")

        self.fields["garage"].queryset = (
            approved_garages
        )

        self.fields["category"].queryset = (
            ServiceCategory.objects.filter(
                is_active=True
            ).order_by("name")
        )

        # An existing service cannot change its garage.

        if self.instance.pk:

            self.fields["garage"].queryset = (
                Garage.objects.filter(
                    pk=self.instance.garage_id,
                    provider=provider
                )
            )

            self.fields["garage"].disabled = True

        self.fields["garage"].empty_label = (
            "Select an approved garage"
        )

        self.fields["category"].empty_label = (
            "Select service category"
        )

        self.fields["estimated_duration"].help_text = (
            "Enter duration in minutes. "
            "Maximum duration is 7 days (10080 minutes)."
        )

        configure_widgets(self)

    def clean_name(self):

        return " ".join(
            self.cleaned_data["name"].split()
        )

    def clean_garage(self):

        garage = self.cleaned_data["garage"]

        if garage.provider_id != self.provider.pk:

            raise forms.ValidationError(
                "You do not own this garage."
            )

        if not garage.is_approved or not garage.is_active:

            raise forms.ValidationError(
                "Select an approved and active garage."
            )

        return garage

    def clean_price(self):

        price = self.cleaned_data["price"]

        if price <= 0:

            raise forms.ValidationError(
                "Service price must be greater than zero."
            )

        return price

    def clean_estimated_duration(self):

        duration = self.cleaned_data["estimated_duration"]

        if not 1 <= duration <= 10080:

            raise forms.ValidationError(
                "Duration must be between 1 and 10080 minutes."
            )

        return duration

    def clean_image(self):

        return process_image(
            self.cleaned_data.get("image")
        )

    def clean(self):

        cleaned_data = super().clean()

        garage = cleaned_data.get("garage")
        category = cleaned_data.get("category")
        name = cleaned_data.get("name")
        vehicle_type = cleaned_data.get("vehicle_type")

        if garage and category and name and vehicle_type:

            existing = Service.objects.filter(
                garage=garage,
                category=category,
                name__iexact=name,
                vehicle_type=vehicle_type
            )

            if self.instance.pk:

                existing = existing.exclude(
                    pk=self.instance.pk
                )

            if existing.exists():

                self.add_error(
                    "name",
                    "This service already exists in your garage."
                )

        return cleaned_data