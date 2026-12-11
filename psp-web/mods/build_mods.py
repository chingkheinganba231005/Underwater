#!/usr/bin/env python3
"""Turn CWCheat entries for one game into a mod list the browser player loads.

Usage:  python3 build_mods.py cheat.db OUT.json GAME-ID [GAME-ID ...]
Example: python3 build_mods.py cheat.db tekken6.json ULUS-10466 ULES-01376 ULJS-00224 NPJH-50184

cheat.db is the community CWCheat database that PPSSPP uses:
  https://github.com/Saramagrean/CWCheat-Database-Plus-
Each cheat becomes {name, category, codes: ["0xADDR 0xVALUE", ...], note}.
"""
import json
import re
import sys


def parse(db_path, wanted):
    games, cur, cheat, category = {}, None, None, 'General'
    with open(db_path, encoding='utf-8', errors='replace') as fh:
        for raw in fh:
            line = raw.strip()
            if line.startswith('_S '):
                gid = line[3:].strip()
                cur = {'id': gid, 'name': '', 'mods': []} if gid in wanted else None
                if cur:
                    games[gid] = cur
                cheat, category = None, 'General'
            elif cur is None:
                continue
            elif line.startswith('_G '):
                cur['name'] = line[3:].strip()
            elif line.startswith('_C'):
                name = line[3:].strip()
                if name.startswith('↑'):          # a note about the previous cheat
                    if cheat:
                        cheat['note'] = name.lstrip('↑').strip('[]# ')
                    cheat = None
                elif name.startswith('_') or name.startswith('['):
                    if set(name[:5]) == {'_'}:    # "____[>>>Category<<<]____" header
                        m = re.search(r'>>>(.*?)<<<', name)
                        category = m.group(1).replace(' Cheats', '') if m else category
                        cheat = None
                        continue
                    cheat = {'name': name, 'category': category, 'codes': []}
                    cur['mods'].append(cheat)
                else:
                    cheat = {'name': name, 'category': category, 'codes': []}
                    cur['mods'].append(cheat)
            elif line.startswith('_L ') and cheat is not None:
                parts = line[3:].split()
                if len(parts) >= 2:
                    cheat['codes'].append(f'{parts[0]} {parts[1]}')
    for g in games.values():
        g['mods'] = [m for m in g['mods'] if m['codes']]
        for m in g['mods']:
            # "[@] ... Must Be Always On" style entries are required by other cheats
            m['required'] = m['name'].startswith('[@]') and 'Off' not in m['name']
    return games


def main():
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    db, out, ids = sys.argv[1], sys.argv[2], set(sys.argv[3:])
    games = parse(db, ids)
    missing = ids - games.keys()
    if missing:
        print('Not found in database:', ', '.join(sorted(missing)))
    data = {
        'source': 'CWCheat Database Plus (github.com/Saramagrean/CWCheat-Database-Plus-), '
                  'community codes collected from the PPSSPP forums and GameHacking.org',
        'games': {gid.replace('-', ''): g for gid, g in games.items()},
    }
    with open(out, 'w', encoding='utf-8') as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
    for g in games.values():
        print(f"{g['id']}  {g['name']}: {len(g['mods'])} mods")


if __name__ == '__main__':
    main()
