#!/usr/bin/env python3
"""Find the first unproven parent on each direct line. All output is private."""
from __future__ import annotations

import argparse
import json
from collections import deque
from pathlib import Path

if __package__:
    from .tree import link_status, model, name, validate, STATUS_LABELS
else:
    from tree import link_status, model, name, validate, STATUS_LABELS


def plan(data: dict, roots: list[str], depth: int = 5) -> list[dict]:
    errors = validate(data)
    if errors:
        raise ValueError('\n'.join(errors))
    family = model(data)
    people = family['people']
    if not roots or not set(roots) <= people.keys():
        raise ValueError('Specify at least one root from the family file')
    if not 1 <= depth <= 50:
        raise ValueError('Depth must be between 1 and 50')
    pending = {}
    for root in dict.fromkeys(roots):
        queue = deque([(root, 0)])
        seen = set()
        while queue:
            child, generation = queue.popleft()
            if child in seen or generation >= depth:
                continue
            seen.add(child)
            for role in ('father', 'mother'):
                parent = family[role].get(child)
                state = link_status(family, child, parent) if parent else 'missing'
                if state == 'documented':
                    queue.append((parent, generation + 1))
                    continue
                key = (child, role)
                task = pending.setdefault(key, {
                    'child': child, 'name': name(people[child]), 'role': role,
                    'parent': parent, 'candidate': name(people[parent]) if parent else '',
                    'status': state, 'roots': {}, 'locations': [],
                    'next': next_step(state, people[child]),
                })
                task['roots'][root] = generation + 1
                for c in family['evidence'].get((child, parent), []):
                    location = {k: c[k] for k in ('source', 'origin', 'page', 'kind')}
                    if location not in task['locations']:
                        task['locations'].append(location)
    priority = {'conflict': 0, 'probable': 1, 'hypothesis': 2, 'missing': 3}
    return sorted(pending.values(), key=lambda t: (
        min(t['roots'].values()), priority[t['status']], -len(t['roots']), t['child'], t['role']))


def next_step(state, person):
    if state == 'conflict':
        return 'Transcrever os trechos discordantes. Distinguir homónimos por cônjuge, lugar e testemunhas.'
    if state in ('hypothesis', 'probable'):
        return 'Abrir o original, conferir a filiação, a margem e a independência das cópias.'
    if any(f['type'] in ('birth', 'baptism') for f in person.get('events', [])):
        return 'Rever a filiação no assento e confrontar o casamento ou a habilitação matrimonial.'
    return 'Localizar o nascimento ou batismo. Se faltar, procurar casamento, inventário ou partilhas.'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--root', action='append', required=True, help='repeat for siblings')
    parser.add_argument('--depth', type=int, default=5)
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args()
    try:
        tasks = plan(json.loads(args.source.read_text(encoding='utf-8')), args.root, args.depth)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(tasks, ensure_ascii=False, indent=2))
        return
    print(f'Plano privado · {len(tasks)} ligações por investigar')
    for number, item in enumerate(tasks, 1):
        role = 'Pai' if item['role'] == 'father' else 'Mãe'
        status = STATUS_LABELS.get(item['status'], 'por identificar')
        roots = ', '.join(f'{r} (geração {n})' for r, n in item['roots'].items())
        print(f"{number}. {role} de {item['name']} ({item['child']}) · {status} · {roots}")
        if item['parent']:
            print(f"   Candidato {item['candidate']} ({item['parent']})")
        for location in item['locations']:
            print(f"   {location['origin']} · {location['page']} · {location['kind']}")
        print('   ' + item['next'])


if __name__ == '__main__':
    main()
