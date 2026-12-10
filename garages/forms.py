from django import forms
from django.core.validators import RegexValidator
from django.core.files.uploadedfile import (
    UploadedFile,
    SimpleUploadedFile
)

from io import BytesIO
from PIL import Image, ImageOps

from accounts.profile_forms import CustomerProfileForm

from .models import Garage


class ProviderProfileForm(CustomerProfileForm):

    pass


class GarageForm(forms.ModelForm):

    phone = forms.CharField(
        max_length=15,
        validators=[
            RegexValidator(
                regex=r"^\+?[0-9]{10,15}\Z",
                message="Enter a valid phone number."
            )
        ]
    )

    pincode = forms.CharField(
        max_length=6,
        validators=[
            RegexValidator(
                regex=r"^[1-9][0-9]{5}\Z",
                message="Enter a valid 6-digit Indian pincode."
            )
        ]
    )

    class Meta:

        model = Garage

        fields = (
            "name",
            "description",
            "phone",
            "email",
            "address",
            "city",
            "state",
            "pincode",
            "latitude",
            "longitude",
            "image"
        )

        widgets = {

            "description": forms.Textarea(
                attrs={"rows": 4}
            ),

            "address": forms.Textarea(
                attrs={"rows": 3}
            ),

            "latitude": forms.NumberInput(
                attrs={
                    "step": "0.000001",
                    "min": -90,
                    "max": 90
                }
            ),

            "longitude": forms.NumberInput(
                attrs={
                    "step": "0.000001",
                    "min": -180,
                    "max": 180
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

        placeholders = {

            "name": "Enter garage name",

            "description": "Describe your garage",

            "phone": "Enter contact number",

            "email": "Enter business email",

            "address": "Enter complete garage address",

            "city": "e.g. Ahmedabad",

            "state": "e.g. Gujarat",

            "pincode": "e.g. 380001",

            "latitude": "e.g. 23.022500",

            "longitude": "e.g. 72.571400"
        }

        for name, field in self.fields.items():

            field.widget.attrs.update({
                "class": "form-control",
                "placeholder": placeholders.get(name, "")
            })

        self.fields["image"].help_text = (
            "Upload JPG, PNG or WebP. "
            "Maximum size: 5 MB. "
            "Maximum dimensions: 4000 x 4000 pixels."
        )

    def clean_email(self):

        return self.cleaned_data["email"].strip().lower()

    def clean_image(self):

        upload = self.cleaned_data.get("image")

        # Preserve the old image or accept a clear request.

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
                "Unable to process this image."
            ) from exc

        return SimpleUploadedFile(
            "garage.jpg",
            output.getvalue(),
            content_type="image/jpeg"
        )

    def clean(self):

        cleaned_data = super().clean()

        latitude = cleaned_data.get("latitude")

        longitude = cleaned_data.get("longitude")

        if latitude is not None:

            if not -90 <= latitude <= 90:

                self.add_error(
                    "latitude",
                    "Latitude must be between -90 and 90."
                )

        if longitude is not None:

            if not -180 <= longitude <= 180:

                self.add_error(
                    "longitude",
                    "Longitude must be between -180 and 180."
                )

        if (
            (latitude is None)
            != (longitude is None)
        ):

            raise forms.ValidationError(
                "Enter both latitude and longitude, "
                "or leave both blank."
            )

        return cleaned_data


class GarageReviewForm(forms.Form):

    decision = forms.ChoiceField(
        choices=[
            ("approve", "Approve Garage"),
            ("reject", "Reject Garage")
        ],
        widget=forms.Select(
            attrs={"class": "form-control"}
        )
    )

    rejection_reason = forms.CharField(
        max_length=500,
        required=False,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 4,
                "placeholder": "Enter the reason for rejection"
            }
        )
    )

    version = forms.CharField(
        widget=forms.HiddenInput()
    )

    def clean(self):

        cleaned_data = super().clean()

        decision = cleaned_data.get("decision")

        reason = cleaned_data.get(
            "rejection_reason", ""
        ).strip()

        if decision == "reject" and not reason:

            self.add_error(
                "rejection_reason",
                "A rejection reason is required."
            )

        cleaned_data["rejection_reason"] = reason

        return cleaned_data