"""Extract a trusted eGarage media backup into an empty directory only."""
import sys
import tarfile
from pathlib import Path

root = Path('/app/media')
if any(root.iterdir()):
    raise SystemExit('Media volume is not empty. Refusing to overwrite existing uploads.')
with tarfile.open(fileobj=sys.stdin.buffer, mode='r|gz') as archive:
    for member in archive:
        if not (member.isdir() or member.isfile()):
            raise SystemExit('Unexpected link or special file in archive; stop and inspect backup.')
        archive.extract(member, path=root, filter='data')
