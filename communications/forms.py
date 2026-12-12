from django import forms

from bookings.models import Booking


class ServiceStatusForm(forms.Form):

    new_status = forms.ChoiceField(
        choices=[
            (
                Booking.Status.IN_PROGRESS,
                "In Progress"
            ),
            (
                Booking.Status.COMPLETED,
                "Completed"
            )
        ],
        widget=forms.HiddenInput()
    )

    remarks = forms.CharField(
        required=False,
        max_length=250,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder":
                    "Describe the latest service progress"
            }
        )
    )


class BookingMessageForm(forms.Form):

    message = forms.CharField(
        required=True,
        max_length=2000,
        strip=True,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 2,
                "placeholder":
                    "Type your message...",
                "maxlength": 2000
            }
        )
    )

    def clean_message(self):

        message = self.cleaned_data[
            "message"
        ].strip()

        if not message:

            raise forms.ValidationError(
                "Message cannot be empty."
            )

        return message