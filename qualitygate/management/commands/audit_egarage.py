from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.db.models import Count
from django.conf import settings
from bookings.models import Booking
from payments.models import Payment
from invoices.models import Invoice
from reviews.models import Review
from checkout.models import CheckoutOrder, GatewayAttempt
from supportdesk.models import SupportCase
from adminanalytics.selectors import verified_payments, date_scope
from django.utils import timezone
from datetime import timedelta


class Command(BaseCommand):
    help = 'Read-only schema, security configuration and payment consistency audit. No gateway calls.'

    def add_arguments(self, parser):
        parser.add_argument('--explain', action='store_true', help='Print estimated booking query plan (not EXPLAIN ANALYZE).')
        parser.add_argument('--strict', action='store_true', help='Exit nonzero when consistency issues are found.')

    def handle(self, *args, **opts):
        success = Payment.objects.filter(status=Payment.Status.SUCCESS)
        verified = verified_payments()
        checks = {
            'Duplicate successful payment booking groups': success.order_by().values('booking_id').annotate(n=Count('pk')).filter(n__gt=1).count(),
            'Success records missing matching local capture evidence': success.exclude(pk__in=verified.values('pk')).count(),
            'Successful payments without invoice': success.exclude(booking_id__in=Invoice.objects.values('booking_id')).count(),
            'Invoices without successful payment': Invoice.objects.exclude(booking_id__in=success.values('booking_id')).count(),
            'Duplicate review booking groups': Review.objects.order_by().values('booking_id').annotate(n=Count('pk')).filter(n__gt=1).count(),
            'Gateway orders requiring reconciliation (no gateway ID)': CheckoutOrder.objects.filter(gateway_order_id__isnull=True).count(),
            'Orders with multiple locally captured attempts': GatewayAttempt.objects.filter(status='captured').order_by().values('order_id').annotate(n=Count('pk')).filter(n__gt=1).count(),
        }
        self.stdout.write('Consistency checks (zero expected; reconcile any nonzero value manually):')
        for label, count in checks.items():
            self.stdout.write(f'{label}: {count}')
        self.stdout.write(f'DEBUG: {settings.DEBUG}; session HTTP-only: {settings.SESSION_COOKIE_HTTPONLY}; '
                          f'CSRF secure: {settings.CSRF_COOKIE_SECURE}; session secure: {settings.SESSION_COOKIE_SECURE}')
        self.stdout.write(f'Razorpay test key configured: {settings.RAZORPAY_KEY_ID.startswith("rzp_test_")}')
        self.stdout.write('Existing indexes / unique constraints (names and columns only):')
        with connection.cursor() as cursor:
            for model in (Booking, Payment, Invoice, Review, CheckoutOrder, GatewayAttempt, SupportCase):
                table = model._meta.db_table
                self.stdout.write(table)
                for name, item in connection.introspection.get_constraints(cursor, table).items():
                    if item.get('index') or item.get('unique') or item.get('primary_key'):
                        self.stdout.write(f'  {name}: {item.get("columns")} unique={bool(item.get("unique"))}')
        if opts['explain']:
            today = timezone.localdate()
            qs = date_scope(Booking.objects.all(), 'created_at', today-timedelta(days=29), today).order_by('-created_at')
            self.stdout.write('Estimated booking query plan:')
            self.stdout.write(qs.explain())
        self.stdout.write('Local audit only: does not independently confirm remote captures, refunds or settlements.')
        if opts['strict'] and any(checks.values()):
            raise CommandError('Consistency audit requires review. No records were changed.')
