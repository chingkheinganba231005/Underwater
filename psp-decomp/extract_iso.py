#!/usr/bin/env python3
"""Unpack a PSP game ISO and report what you need to start reverse engineering it.

Usage:  python3 extract_iso.py GAME.iso [OUT_DIR]

Uses only the Python standard library. It:
  * extracts every file from the ISO9660 image into OUT_DIR (default: GAME_extracted/)
  * reads PSP_GAME/PARAM.SFO (game title, game ID, firmware version)
  * checks PSP_GAME/SYSDIR/EBOOT.BIN, the main executable: a plain ELF can go straight
    into Ghidra; a "~PSP" file is encrypted and must be decrypted first (see README.md)
  * lists the other code modules (.prx) the game ships with
"""
import json
import os
import struct
import sys

SECTOR = 2048


def read_sector(f, lba, count=1):
    f.seek(lba * SECTOR)
    return f.read(count * SECTOR)


def parse_dir_records(data):
    i = 0
    while i < len(data):
        length = data[i]
        if length == 0:  # records never cross a sector boundary: skip to the next sector
            i = (i // SECTOR + 1) * SECTOR
            continue
        rec = data[i:i + length]
        lba = struct.unpack_from('<I', rec, 2)[0]
        size = struct.unpack_from('<I', rec, 10)[0]
        flags = rec[25]
        name_len = rec[32]
        name = rec[33:33 + name_len]
        i += length
        if name in (b'\x00', b'\x01'):  # "." and ".."
            continue
        name = name.decode('ascii', 'replace').split(';')[0]
        yield name, lba, size, bool(flags & 2)


def walk(f, lba, size, path=''):
    data = read_sector(f, lba, (size + SECTOR - 1) // SECTOR)[:size]
    for name, c_lba, c_size, is_dir in parse_dir_records(data):
        p = f'{path}/{name}' if path else name
        if is_dir:
            yield from walk(f, c_lba, c_size, p)
        else:
            yield p, c_lba, c_size


def parse_sfo(blob):
    magic, _ver, key_tab, data_tab, count = struct.unpack_from('<4sIIII', blob, 0)
    if magic != b'\x00PSF':
        return {}
    out = {}
    for n in range(count):
        k_off, fmt, length, _max, d_off = struct.unpack_from('<HHIII', blob, 20 + n * 16)
        key = blob[key_tab + k_off:].split(b'\x00', 1)[0].decode()
        raw = blob[data_tab + d_off:data_tab + d_off + length]
        out[key] = struct.unpack('<I', raw)[0] if fmt == 0x0404 else raw.rstrip(b'\x00').decode('utf-8', 'replace')
    return out


def classify_exe(path):
    with open(path, 'rb') as fh:
        head = fh.read(4)
    if head == b'\x7fELF':
        return 'plain ELF (not encrypted): load it into Ghidra directly'
    if head == b'~PSP':
        return 'encrypted (~PSP): decrypt it first, see README.md'
    if head == b'\x00PBP':
        return 'PBP container'
    return f'unknown format (first bytes {head.hex()})'


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    iso = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.splitext(iso)[0] + '_extracted'

    with open(iso, 'rb') as f:
        if f.read(4) == b'CISO':
            sys.exit('This is a compressed .cso. Convert it to .iso first (for example with maxcso --decompress).')
        pvd = read_sector(f, 16)
        if pvd[1:6] != b'CD001':
            sys.exit('Not an ISO9660 image.')
        root = pvd[156:156 + 34]
        root_lba = struct.unpack_from('<I', root, 2)[0]
        root_size = struct.unpack_from('<I', root, 10)[0]

        files = list(walk(f, root_lba, root_size))
        for p, lba, size in files:
            dest = os.path.join(out, *p.split('/'))
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            f.seek(lba * SECTOR)
            remaining = size
            with open(dest, 'wb') as o:
                while remaining:
                    chunk = f.read(min(remaining, 1 << 20))
                    if not chunk:
                        break
                    o.write(chunk)
                    remaining -= len(chunk)

    print(f'Extracted {len(files)} files to {out}')

    report = {'files': len(files)}
    sfo = os.path.join(out, 'PSP_GAME', 'PARAM.SFO')
    if os.path.exists(sfo):
        with open(sfo, 'rb') as fh:
            info = parse_sfo(fh.read())
        report['title'] = info.get('TITLE')
        report['game_id'] = info.get('DISC_ID')
        report['firmware'] = info.get('PSP_SYSTEM_VER')
        print(f"Game: {report['title']}  ID: {report['game_id']}  needs firmware {report['firmware']}")

    sysdir = os.path.join(out, 'PSP_GAME', 'SYSDIR')
    for exe in ('EBOOT.BIN', 'BOOT.BIN'):
        p = os.path.join(sysdir, exe)
        if os.path.exists(p) and os.path.getsize(p) > 0:
            report[exe] = classify_exe(p)
            print(f'{exe}: {report[exe]}')

    prx = sorted(p for p, _, _ in files if p.lower().endswith('.prx'))
    report['modules'] = prx
    if prx:
        print(f'{len(prx)} code modules (.prx):')
        for p in prx:
            print('  ' + p)

    with open(os.path.join(out, 'report.json'), 'w') as fh:
        json.dump(report, fh, indent=2)


if __name__ == '__main__':
    main()
