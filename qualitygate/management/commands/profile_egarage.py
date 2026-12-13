from statistics import median
from time import perf_counter
from datetime import timedelta
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from adminanalytics.selectors import report
from bookings.models import Booking
from reviews.selectors import public_reviews


class Command(BaseCommand):
    help = 'Measure local read-only ORM workloads. No HTTP, gateway calls, or record changes.'

    def add_arguments(self, parser):
        parser.add_argument('--runs', type=int, default=5)
        parser.add_argument('--days', type=int, default=30)

    def handle(self, *args, **opts):
        if not settings.DEBUG:
            raise CommandError('Run profiling only in your development environment.')
        runs, days = opts['runs'], opts['days']
        if not 1 <= runs <= 30 or not 1 <= days <= 366:
            raise CommandError('Use 1–30 runs and 1–366 days.')
        end = timezone.localdate()
        start = end - timedelta(days=days-1)
        workloads = {
            'Analytics report': lambda: report(start, end),
            'Latest 20 booking rows': lambda: list(Booking.objects.select_related('customer', 'service__garage').order_by('-pk')[:20]),
            'Latest 20 public reviews': lambda: list(public_reviews().select_related('booking__service__garage').order_by('-pk')[:20]),
        }
        for name, work in workloads.items():
            work()  # warm-up excluded
            durations, counts = [], []
            for _ in range(runs):
                with CaptureQueriesContext(connection) as queries:
                    before = perf_counter()
                    work()
                    durations.append((perf_counter()-before)*1000)
                counts.append(len(queries))
            self.stdout.write(f'{name}: median={median(durations):.1f} ms, max={max(durations):.1f} ms, queries={min(counts)}–{max(counts)}')
        self.stdout.write('Single-process warm-cache measurements, not concurrent load-test or production SLA.')
