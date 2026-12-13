"""Small public-page smoke benchmark against a running local development server."""
from concurrent.futures import ThreadPoolExecutor
from statistics import median
from time import perf_counter
from urllib.request import Request, build_opener, HTTPRedirectHandler, ProxyHandler
from django.core.management.base import BaseCommand, CommandError


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Command(BaseCommand):
    help = 'Run bounded HTTP GET checks against 127.0.0.1:8000 only. No authenticated actions.'

    def add_arguments(self, parser):
        parser.add_argument('--runs', type=int, default=5)
        parser.add_argument('--workers', type=int, default=2)

    def handle(self, *args, **opts):
        runs, workers = opts['runs'], opts['workers']
        if not 1 <= runs <= 20 or not 1 <= workers <= 4:
            raise CommandError('Use 1–20 runs and 1–4 workers.')
        errors = 0
        for path in ('/', '/accounts/login/', '/services/', '/reviews/'):
            def fetch(_):
                started = perf_counter()
                try:
                    opener = build_opener(ProxyHandler({}), NoRedirect())
                    with opener.open(Request('http://127.0.0.1:8000' + path), timeout=10) as response:
                        response.read(2_000_000)
                        ok = response.status == 200
                except (OSError, ValueError):
                    ok = False
                return ok, (perf_counter()-started)*1000
            with ThreadPoolExecutor(max_workers=workers) as executor:
                results = list(executor.map(fetch, range(runs)))
            times = [elapsed for ok, elapsed in results if ok]
            failures = runs-len(times)
            errors += failures
            timing = f'median={median(times):.1f} ms max={max(times):.1f} ms' if times else 'no successful responses'
            self.stdout.write(f'{path}: {len(times)}/{runs} HTTP 200; {timing}')
        if errors:
            raise CommandError(f'{errors} request(s) failed; inspect the local server logs.')
