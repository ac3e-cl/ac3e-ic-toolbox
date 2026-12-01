#!/usr/bin/env python3
"""Validate manifest GF precheck pins, then its own immutable source/lock."""
import json
from pathlib import Path
import re
import sys


def validate(manifest, source=None):
    entries = json.loads(Path(manifest).read_text())['librelanePrechecks']
    if set(entries) != {'gf'}:
        raise ValueError('Expected only GF precheck pins')
    pins = entries['gf']
    for field in ('commit', 'librelaneCommit', 'pdkCommit'):
        if not re.fullmatch(r'[0-9a-f]{40}', pins[field]):
            raise ValueError(f'Invalid precheck {field}')
    if not isinstance(pins['url'], str) or not pins['url'] or re.search(r'\s', pins['url']):
        raise ValueError('Invalid precheck url')
    for field in ('version', 'cielVersion'):
        if not re.fullmatch(r'\d+\.\d+\.\d+', pins[field]):
            raise ValueError(f'Invalid precheck {field}')
    if pins['pdk'] != 'gf180mcuD':
        raise ValueError('Only GF180MCU-D precheck is supported')
    if source is not None:
        source = Path(source)
        nodes = json.loads((source / 'flake.lock').read_text())['nodes']
        if nodes['librelane']['locked']['rev'] != pins['librelaneCommit']:
            raise ValueError('Precheck LibreLane lock mismatch')
        match = re.search(r'^PDK_COMMIT\s*\?=\s*([0-9a-f]{40})\s*$',
                          (source / 'Makefile').read_text(), re.M)
        if match is None or match[1] != pins['pdkCommit']:
            raise ValueError('Precheck PDK pin mismatch')
    return '\t'.join(pins[field] for field in
                     ('url', 'commit', 'pdkCommit', 'cielVersion'))


if __name__ == '__main__':
    try:
        if len(sys.argv) not in (2, 3):
            raise ValueError('Usage: precheck-pins.py MANIFEST [SOURCE]')
        print(validate(*sys.argv[1:]))
    except (KeyError, TypeError, ValueError, OSError) as error:
        sys.exit(f'Invalid GF precheck pins: {error}')
