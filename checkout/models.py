import uuid
from django.db import models
from django.db.models import Q


def new_receipt():
    return 'eg_' + uuid.uuid4().hex


class CheckoutOrder(models.Model):
    booking = models.OneToOneField('bookings.Booking', on_delete=models.PROTECT)
    receipt = models.CharField(max_length=40, unique=True, default=new_receipt, editable=False)
    gateway_order_id = models.CharField(max_length=100, unique=True, null=True, blank=True)
    amount_paise = models.PositiveBigIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(amount_paise__gt=0), name='checkout_amount_positive')]

    def __str__(self):
        return self.receipt


class GatewayAttempt(models.Model):
    order = models.ForeignKey(CheckoutOrder, on_delete=models.PROTECT, related_name='attempts')
    gateway_payment_id = models.CharField(max_length=100, unique=True)
    status = models.CharField(max_length=20, choices=[('created', 'Created'), ('authorized', 'Authorized'), ('failed', 'Failed'), ('captured', 'Captured')])
    method = models.CharField(max_length=30, blank=True)
    updated_at = models.DateTimeField(auto_now=True)


class WebhookReceipt(models.Model):
    event_id = models.CharField(max_length=200, unique=True)
    body_hash = models.CharField(max_length=64)
    event_type = models.CharField(max_length=100)
    processed_at = models.DateTimeField(auto_now_add=True)
