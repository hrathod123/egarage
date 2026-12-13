from django.core.management.base import BaseCommand
from django.db import transaction
from support.models import Dispute
from supportdesk.models import SupportCase, SupportHistory


class Command(BaseCommand):
    help = 'Link existing booking disputes to the support desk without modifying their data.'

    def handle(self, *args, **options):
        count = 0
        for dispute_id in Dispute.objects.values_list('pk', flat=True).iterator():
            with transaction.atomic():
                dispute = Dispute.objects.select_for_update().get(pk=dispute_id)
                case, created = SupportCase.objects.get_or_create(dispute=dispute)
                if created:
                    SupportHistory.objects.create(case=case, action='Existing dispute imported',
                        new_status=dispute.status, details='Original dispute retained; earlier history not reconstructed.')
                    count += 1
        self.stdout.write(self.style.SUCCESS(f'Linked {count} existing dispute(s).'))
