from datetime import timedelta
from django import forms
from django.utils import timezone

class DateRangeForm(forms.Form):
    start = forms.DateField(widget=forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'), input_formats=['%Y-%m-%d'])
    end = forms.DateField(widget=forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'), input_formats=['%Y-%m-%d'])

    def clean(self):
        data = super().clean()
        start, end = data.get('start'), data.get('end')
        if start and end:
            if start > end:
                raise forms.ValidationError('Start date must not be after end date.')
            if end > timezone.localdate():
                raise forms.ValidationError('End date cannot be in the future.')
            if (end - start).days > 365:
                raise forms.ValidationError('Select at most 366 calendar days.')
        return data

    @classmethod
    def from_query(cls, query):
        today = timezone.localdate()
        if 'start' not in query and 'end' not in query:
            return cls({'start': today - timedelta(days=29), 'end': today})
        return cls(query)

class UserFilterForm(forms.Form):
    q = forms.CharField(required=False, max_length=100, label='Search')
    role = forms.ChoiceField(required=False, choices=[('', 'All roles'), ('customer', 'Customers'), ('service_provider', 'Providers')])
    active = forms.ChoiceField(required=False, choices=[('', 'All statuses'), ('yes', 'Active'), ('no', 'Inactive')])

class AccountActionForm(forms.Form):
    action = forms.ChoiceField(choices=[('activate', 'Activate'), ('deactivate', 'Deactivate')])
    reason = forms.CharField(min_length=5, max_length=250, strip=True)
