from django import forms
from django.utils import timezone

from garages.models import Garage
from vehicles.models import Vehicle

from .models import TimeSlot
from .selectors import available_slots


def style_fields(form):

    for field in form.fields.values():

        if not field.widget.is_hidden:
            field.widget.attrs["class"] = "form-control"


# =========================================
# PROVIDER TIME SLOT FORM
# =========================================

class TimeSlotForm(forms.Form):

    garage = forms.ModelChoiceField(
        queryset=Garage.objects.none(),
        empty_label="Select approved garage"
    )

    start_time = forms.DateTimeField(
        label="Appointment Start",
        input_formats=["%Y-%m-%dT%H:%M"],
        widget=forms.DateTimeInput(
            format="%Y-%m-%dT%H:%M",
            attrs={"type": "datetime-local"}
        )
    )

    end_time = forms.DateTimeField(
        label="Appointment End",
        input_formats=["%Y-%m-%dT%H:%M"],
        widget=forms.DateTimeInput(
            format="%Y-%m-%dT%H:%M",
            attrs={"type": "datetime-local"}
        )
    )

    def __init__(self, *args, provider, **kwargs):

        super().__init__(*args, **kwargs)

        self.fields["garage"].queryset = Garage.objects.filter(
            provider=provider,
            is_active=True,
            is_approved=True
        ).order_by("name")

        minimum = timezone.localtime(
            timezone.now()
        ).strftime("%Y-%m-%dT%H:%M")

        self.fields["start_time"].widget.attrs["min"] = minimum
        self.fields["end_time"].widget.attrs["min"] = minimum

        style_fields(self)

    def clean(self):

        data = super().clean()

        start = data.get("start_time")
        end = data.get("end_time")

        if start and start <= timezone.now():
            self.add_error(
                "start_time",
                "Start time must be in the future."
            )

        if start and end and end <= start:
            self.add_error(
                "end_time",
                "End time must be after start time."
            )

        return data


# =========================================
# CUSTOMER DATE SELECTION
# =========================================

class AppointmentDateForm(forms.Form):

    day = forms.DateField(
        label="Appointment Date",
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(
            format="%Y-%m-%d",
            attrs={"type": "date"}
        )
    )

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.fields["day"].widget.attrs["min"] = (
            timezone.localdate().isoformat()
        )

        style_fields(self)

    def clean_day(self):

        day = self.cleaned_data["day"]

        if day < timezone.localdate():
            raise forms.ValidationError(
                "Appointment date cannot be in the past."
            )

        return day


# =========================================
# CUSTOM TIME SLOT DISPLAY
# =========================================

class SlotChoiceField(forms.ModelChoiceField):

    def label_from_instance(self, slot):

        start = timezone.localtime(
            slot.start_time
        )

        end = timezone.localtime(
            slot.end_time
        )

        return (
            f"{start:%d %b, %I:%M %p} — "
            f"{end:%d %b, %I:%M %p}"
        )


# =========================================
# CUSTOMER BOOKING FORM
# =========================================

class BookingForm(forms.Form):

    vehicle = forms.ModelChoiceField(
        queryset=Vehicle.objects.none(),
        empty_label="Select your vehicle"
    )

    slot = SlotChoiceField(
        queryset=TimeSlot.objects.none(),
        empty_label="Select available time slot"
    )

    day = forms.DateField(
        widget=forms.HiddenInput()
    )

    expected_price = forms.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=0,
        widget=forms.HiddenInput()
    )

    expected_duration = forms.IntegerField(
        min_value=1,
        widget=forms.HiddenInput()
    )

    def __init__(
        self,
        *args,
        customer,
        service,
        day,
        **kwargs
    ):

        super().__init__(*args, **kwargs)

        self.fields["vehicle"].queryset = Vehicle.objects.filter(
            owner=customer,
            is_active=True,
            vehicle_type=service.vehicle_type
        ).order_by("brand", "model_name")

        if day is not None:

            self.fields["slot"].queryset = (
                available_slots(service, day)
            )

        self.initial.update({
            "day": day,
            "expected_price": service.price,
            "expected_duration": service.estimated_duration
        })

        style_fields(self)

    def clean_day(self):

        day = self.cleaned_data["day"]

        if day < timezone.localdate():

            raise forms.ValidationError(
                "Appointment date cannot be in the past."
            )

        return day


# =========================================
# BOOKING CANCELLATION FORM
# =========================================

class CancellationForm(forms.Form):

    reason = forms.CharField(
        label="Cancellation Reason",
        max_length=250,
        required=True,
        widget=forms.Textarea(
            attrs={
                "rows": 3,
                "placeholder": "Enter cancellation reason"
            }
        )
    )

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)
        style_fields(self)