"""Family integrity checks and explicit, independent parentage citations. No I/O."""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from graphlib import CycleError, TopologicalSorter

TAGS = {'birth': 'BIRT', 'baptism': 'BAPM', 'death': 'DEAT', 'burial': 'BURI',
        'marriage': 'MARR', 'other': 'EVEN', 'exposure': 'EVEN'}
LEVELS = ('image', 'record', 'catalog', 'information', 'blocked')
ROLES = ('husband_id', 'wife_id')


def normalized(value: str) -> str:
    return ' '.join(unicodedata.normalize('NFC', value).casefold().split())


def relationship(citations: list[dict], sources: dict) -> str:
    """A claim is about one parent. Origins are records, not sites or copies."""
    origins = set()
    locations = set()
    direct = False
    for citation in citations:
        if citation['kind'] == 'against':
            return 'conflict'
        source = sources.get(citation['source'], {})
        level = source.get('level')
        if level not in ('image', 'record'):
            continue
        if not citation['page'].strip() or not citation['origin'].strip():
            continue
        if level == 'image' and citation['kind'] == 'direct':
            direct = True
        origins.add(normalized(citation['origin']))
        locations.add((citation['source'], normalized(citation['page'])))
    if direct:
        return 'documented'
    return 'probable' if len(origins) >= 2 and len(locations) >= 2 else 'hypothesis'


def evidence(data: dict) -> dict:
    return {(entry['child'], entry['parent']): entry['citations']
            for family in data.get('families', []) for entry in family.get('parentage', [])}


def validate_family(data: dict, parse_date) -> list[str]:
    """Cross-reference validation for both exporters, without third-party modules."""
    problems = []
    if not isinstance(data, dict):
        return ['expected a family object']

    def rows(owner, key):
        value = owner.get(key, [])
        if not isinstance(value, list) or not all(isinstance(row, dict) for row in value):
            problems.append(f'{key}: expected a list of objects')
            return []
        return value

    def present(value):
        return isinstance(value, str) and bool(value.strip())

    def strings(row, fields):
        for key in fields:
            if key in row and not isinstance(row[key], str):
                problems.append(f'{key}: expected a string')

    def identifiers(entries, label, pattern):
        found = set()
        for row in entries:
            key = row.get('id')
            if not present(key) or not re.fullmatch(pattern, key):
                problems.append(f'invalid {label} identifier: {key!r}')
            elif key in found:
                problems.append(f'duplicate {label} identifier: {key}')
            else:
                found.add(key)
        return found

    strings(data, ('title',))
    people, unions, sources = (rows(data, k) for k in ('people', 'families', 'sources'))
    persons = identifiers(people, 'person', r'P-[0-9]{4}')
    identifiers(unions, 'family', r'F-[0-9]{4}')
    source_ids = identifiers(sources, 'source', r'.+')
    if not persons:
        problems.append('no people')
    for s in sources:
        strings(s, ('note', 'title', 'publication', 'author'))
        if 'level' in s and s['level'] not in LEVELS:
            problems.append('unknown source level')
        if 'public' in s and not isinstance(s['public'], bool):
            problems.append('public must be boolean')
    xrefs = set()
    for key in sorted(source_ids):
        xref = re.sub(r'[^A-Za-z0-9_]', '', key)
        if not xref or xref in xrefs:
            problems.append(f'empty or duplicate GEDCOM source pointer: {key!r}')
        xrefs.add(xref)

    def check_fact(owner, fact):
        strings(fact, ('type', 'gedcom', 'place', 'date', 'qualifier', 'page', 'source'))
        if 'source' in fact:
            ref = fact['source']
            if not present(ref) or ref not in source_ids:
                problems.append(f'{owner}: source {ref!r} does not exist')
        elif fact.get('page'):
            problems.append(f'{owner}: page without a source')
        if 'date' in fact or 'qualifier' in fact:
            if not present(fact.get('date')) or not isinstance(fact.get('qualifier', ''), str):
                problems.append(f'{owner}: date missing or invalid')
            else:
                try:
                    parse_date(fact['date'], fact.get('qualifier', 'exact'))
                except ValueError as exc:
                    problems.append(f'{owner}: {exc}')

    for person in people:
        pid = person.get('id')
        strings(person, ('name', 'surname', 'sex'))
        if not present(person.get('name')):
            problems.append(f'{pid}: name required')
        if 'historical' in person and not isinstance(person['historical'], bool):
            problems.append(f'{pid}: historical must be boolean')
        if 'private' in person and not isinstance(person['private'], bool):
            problems.append(f'{pid}: private must be boolean')
        if person.get('sex', 'U') not in ('M', 'F', 'U'):
            problems.append(f'{pid}: invalid sex')
        for fact in rows(person, 'events'):
            check_fact(pid, fact)
            tag = TAGS.get(str(fact.get('type')))
            if not tag or tag != fact.get('gedcom'):
                problems.append(f'{pid}: event type and GEDCOM tag must agree')

    counts = Counter()
    graph = TopologicalSorter()
    seen = set()
    for family in unions:
        fid = family.get('id')
        parents = []
        for role in ROLES:
            if role in family:
                parent = family[role]
                if not present(parent) or parent not in persons:
                    problems.append(f'{fid}: {role} does not exist ({parent!r})')
                else:
                    parents.append(parent)
        if not parents:
            problems.append(f'{fid}: family without any spouse')
        if len(set(parents)) < len(parents):
            problems.append(f'{fid}: same person in both parent roles')
        children = family.get('children', [])
        if not isinstance(children, list):
            problems.append(f'{fid}: children must be an array')
            children = []
        for child in children:
            if not present(child) or child not in persons:
                problems.append(f'{fid}: child does not exist ({child!r})')
                continue
            counts[child] += 1
            graph.add(child, *parents)
        marriage = family.get('marriage', {})
        if not isinstance(marriage, dict):
            problems.append(f'{fid}: invalid marriage')
        else:
            check_fact(fid, marriage)
        for claim in rows(family, 'parentage'):
            child, parent = claim.get('child'), claim.get('parent')
            if (not present(child) or not present(parent) or
                    child not in children or parent not in parents):
                problems.append(f'{fid}: citation outside this family')
                continue
            if (child, parent) in seen:
                problems.append(f'{fid}: duplicate claim for {child} and {parent}')
            seen.add((child, parent))
            citations = rows(claim, 'citations')
            if not citations:
                problems.append(f'{fid}: missing citations')
            locators = {}
            for citation in citations:
                strings(citation, ('transcription',))
                if (not all(present(citation.get(k)) for k in ('source', 'origin', 'page'))
                        or citation['source'] not in source_ids
                        or citation.get('kind') not in ('direct', 'indirect', 'against')):
                    problems.append(f'{fid}: invalid citation for {child} and {parent}')
                    continue
                key = (citation['source'], normalized(citation['page']))
                origin = normalized(citation['origin'])
                if locators.setdefault(key, origin) != origin:
                    problems.append(f'{fid}: conflicting origins at the same source and page')
    for child, count in counts.items():
        if count > 1:
            problems.append(f'{child}: appears as a child in {count} families or repeated entries')
    try:
        graph.prepare()
    except CycleError as exc:
        problems.append('ancestry cycle: ' + ' -> '.join(exc.args[1]))
    return problems
