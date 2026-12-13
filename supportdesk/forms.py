from django import forms
from django.contrib.auth import get_user_model
from support.models import Dispute
from .access import own_bookings, admins
from .models import SupportCase


class BookingChoice(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return f'{obj.service_name} — {obj.reference}'


class CreateTicketForm(forms.Form):
    booking = BookingChoice(queryset=None, required=False, empty_label='No booking / General support')
    category = forms.ChoiceField(choices=Dispute.Category.choices)
    subject = forms.CharField(max_length=200)
    description = forms.CharField(max_length=4000, widget=forms.Textarea(attrs={'rows': 6}))

    def __init__(self, user, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['booking'].queryset = own_bookings(user).order_by('-pk')

    def clean(self):
        data = super().clean()
        if not data.get('booking') and data.get('category') not in (None, 'other'):
            self.add_error('booking', 'Select a booking for this type of complaint.')
        return data


class ReplyForm(forms.Form):
    body = forms.CharField(max_length=2000, widget=forms.Textarea(attrs={'rows': 3, 'placeholder': 'Write your reply'}))


class AssignmentForm(forms.Form):
    assigned_admin = forms.ModelChoiceField(queryset=get_user_model().objects.none(), required=False,
                                            empty_label='Unassigned')
    priority = forms.ChoiceField(choices=SupportCase.Priority.choices)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['assigned_admin'].queryset = get_user_model().objects.filter(pk__in=[u.pk for u in admins()])


class StatusForm(forms.Form):
    status = forms.ChoiceField(choices=Dispute.Status.choices)
    remarks = forms.CharField(required=False, max_length=2000, widget=forms.Textarea(attrs={'rows': 3}))
