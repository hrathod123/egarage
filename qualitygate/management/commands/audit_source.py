import re
from pathlib import Path
from django.conf import settings
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = 'List locations of potentially risky source constructs for manual review (no source text or secret values printed).'

    def handle(self, *args, **opts):
        patterns = {
            'CSRF exemption': re.compile(r'\bcsrf_exempt\b'),
            'Raw HTML / escaping bypass': re.compile(r'\bmark_safe\b|\|\s*safe\b|autoescape\s+off|\binnerHTML\b|\bouterHTML\b|insertAdjacentHTML|document\.write\s*\('),
            'Raw SQL review': re.compile(r'\.raw\s*\(|\.execute\s*\('),
            'Potential dynamic evaluation': re.compile(r'\beval\s*\(|\bexec\s*\('),
        }
        root = Path(settings.BASE_DIR)
        ignored = {'.git', 'venv', '.venv', 'media', 'staticfiles', '__pycache__', 'node_modules', 'vendor', 'migrations'}
        import os
        hits = 0
        for directory, dirs, files in os.walk(root):
            dirs[:] = sorted(d for d in dirs if d not in ignored and not d.startswith('.'))
            for name in sorted(files):
                path = Path(directory) / name
                if path.suffix not in ('.py', '.html', '.js') or path.resolve() == Path(__file__).resolve():
                    continue
                if path.is_symlink() or path.stat().st_size > 2_000_000:
                    continue
                for number, line in enumerate(path.read_text(encoding='utf-8', errors='replace').splitlines(), 1):
                    for label, pattern in patterns.items():
                        if pattern.search(line):
                            hits += 1
                            self.stdout.write(f'{path.relative_to(root)}:{number} — {label}')
        self.stdout.write(f'{hits} review hints; false positives are expected. This is not a vulnerability scanner.')
