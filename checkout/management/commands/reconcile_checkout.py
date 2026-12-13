from django.core.management.base import BaseCommand, CommandError
from django.core.exceptions import ValidationError, ObjectDoesNotExist
from django.db import IntegrityError
from checkout import gateway
from checkout.models import CheckoutOrder
from checkout.operations import attach_order, reconcile_order


class Command(BaseCommand):
    help = 'Recover a test checkout using an existing Razorpay order. Never creates an order.'

    def add_arguments(self, parser):
        parser.add_argument('booking_id', type=int)
        group = parser.add_mutually_exclusive_group()
        group.add_argument('--order-id', help='Existing order ID from the Test Dashboard, matched by receipt.')
        group.add_argument('--retry-create', action='store_true', help='Only after checking the dashboard: retry the SAME receipt, never a replacement receipt.')

    def handle(self, *args, **options):
        try:
            intent = CheckoutOrder.objects.get(booking_id=options['booking_id'])
            if options['order_id']:
                data = gateway.fetch_order(options['order_id'])
                intent = attach_order(intent.booking_id, data)
            if options['retry_create']:
                if intent.gateway_order_id:
                    raise gateway.PaymentError('This order is already attached; use normal reconciliation.')
                data = gateway.create_order(intent.receipt, intent.amount_paise)
                intent = attach_order(intent.booking_id, data)
            if not intent.gateway_order_id:
                raise gateway.PaymentError(f'Find receipt {intent.receipt} in the Test Dashboard, then supply --order-id. Do not create a replacement blindly.')
            status = reconcile_order(intent)
        except (gateway.PaymentError, ValidationError, ObjectDoesNotExist, IntegrityError) as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(self.style.SUCCESS(f'Booking {intent.booking_id}: {status}'))
