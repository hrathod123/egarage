from django.conf import settings
from django.db import models
from django.db.models import Q
from support.models import Dispute


class SupportCase(models.Model):
    """Booking disputes use the original Dispute row as their source of truth.
    General support tickets store the same workflow fields locally.
    """
    class Priority(models.TextChoices):
        LOW = 'low', 'Low'
        MEDIUM = 'medium', 'Medium'
        HIGH = 'high', 'High'
        URGENT = 'urgent', 'Urgent'

    dispute = models.OneToOneField(Dispute, null=True, blank=True, on_delete=models.PROTECT,
                                   related_name='desk_case')
    raised_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                  on_delete=models.PROTECT, related_name='general_support_cases')
    assigned_admin = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                       on_delete=models.PROTECT, related_name='assigned_general_cases')
    subject = models.CharField(max_length=200, blank=True)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=20, choices=Dispute.Category.choices, default='other')
    status = models.CharField(max_length=20, choices=Dispute.Status.choices, default='open')
    resolution = models.TextField(blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    priority = models.CharField(max_length=10, choices=Priority.choices, default=Priority.MEDIUM)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at', '-pk']
        constraints = [models.CheckConstraint(
            condition=(Q(dispute__isnull=False, raised_by__isnull=True) |
                       Q(dispute__isnull=True, raised_by__isnull=False)),
            name='supportdesk_case_has_one_source')]

    @property
    def record(self):
        return self.dispute if self.dispute_id else self

    @property
    def reference(self):
        return f'SUP-{self.pk:06d}'

    @property
    def booking(self):
        return self.dispute.booking if self.dispute_id else None

    def __str__(self):
        return self.reference


class SupportMessage(models.Model):
    case = models.ForeignKey(SupportCase, on_delete=models.PROTECT, related_name='messages')
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    body = models.TextField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at', 'pk']


class SupportHistory(models.Model):
    case = models.ForeignKey(SupportCase, on_delete=models.PROTECT, related_name='history')
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT)
    action = models.CharField(max_length=40)
    old_status = models.CharField(max_length=20, blank=True)
    new_status = models.CharField(max_length=20, blank=True)
    details = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at', 'pk']
