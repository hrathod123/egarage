"""Convert Windows pip freeze to Linux input without silently dropping arbitrary packages."""
import re
import sys
from pathlib import Path

source, target = map(Path, sys.argv[1:3])
windows_only = {'pywin32', 'pypiwin32', 'pywinpty', 'windows-curses', 'win32-setctime'}
lines = []
for raw in source.read_text(encoding='utf-8-sig').splitlines():
    line = raw.strip()
    if not line or line.startswith('#'):
        continue
    match = re.fullmatch(r'([A-Za-z0-9_.-]+)==([^\s;]+)', line)
    if not match:
        raise SystemExit('Expected pinned package==version lines; review local paths, editable or nonstandard requirements manually.')
    name = re.sub(r'[-_.]+', '-', match.group(1)).lower()
    if name in windows_only:
        print(f'Skipping Windows-only package: {name}')
        continue
    lines.append(line)
if not lines:
    raise SystemExit('No Linux requirements found.')
target.write_text('\n'.join(lines) + '\n', encoding='utf-8')
