from django import forms
from .gateway import valid_id, SIGNATURE_PATTERN


class PaymentVerificationForm(forms.Form):
    razorpay_order_id = forms.CharField(max_length=100)
    razorpay_payment_id = forms.CharField(max_length=100)
    razorpay_signature = forms.CharField(max_length=64)

    def clean_razorpay_order_id(self):
        value = self.cleaned_data['razorpay_order_id']
        if not valid_id(value, 'order'):
            raise forms.ValidationError('Invalid order ID.')
        return value

    def clean_razorpay_payment_id(self):
        value = self.cleaned_data['razorpay_payment_id']
        if not valid_id(value, 'pay'):
            raise forms.ValidationError('Invalid payment ID.')
        return value

    def clean_razorpay_signature(self):
        value = self.cleaned_data['razorpay_signature']
        if not SIGNATURE_PATTERN.fullmatch(value):
            raise forms.ValidationError('Invalid signature.')
        return value
