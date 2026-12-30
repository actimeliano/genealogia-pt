#!/usr/bin/env python3
"""Generate and validate GEDCOM 5.5.1 from a family JSON file.

Usage:
    python tools/gedcom.py exemplos/familia.json                 # writes exemplos/familia.ged
    python tools/gedcom.py exemplos/familia.json --out x.ged
    python tools/gedcom.py exemplos/familia.json --check         # only validates, does not write

The goal is an honest file: where the father is missing, no father is invented.
"""

from __future__ import annotations

import argparse
import calendar
import json
import re
import sys
from pathlib import Path

if __package__:
    from .kinship import ROLES, evidence, relationship, validate_family
else:
    from kinship import ROLES, evidence, relationship, validate_family

MONTHS = ['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN',
         'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC']

QUALIFIERS = {
    'exact': '',
    'approximate': 'ABT ',
    'before': 'BEF ',
    'after': 'AFT ',
}


def _month(number: int) -> str:
    if not 1 <= number <= 12:
        raise ValueError(f'invalid month: {number}')
    return MONTHS[number - 1]


def _day_month_year(day: int, month: int, year: int) -> str:
    """Reject days that do not exist. Until 1582 leap years are those of the Julian calendar."""
    month_name = _month(month)
    leap = calendar.isleap(year) or (year <= 1582 and year % 4 == 0)
    last = 29 if month == 2 and leap else calendar.mdays[month]
    if not 1 <= day <= last:
        raise ValueError(f'invalid day: {day:02d}/{month:02d}/{year}')
    return f'{day:02d} {month_name} {year}'


def gedcom_date(text: str, qualifier: str = 'exact') -> str:
    """Convert 26/11/1899 or 1875-03-27 into a GEDCOM date, with a qualifier."""
    text = (text or '').strip()
    if not text:
        return ''
    span = re.fullmatch(r'([0-9]{4})\s*[–-]\s*([0-9]{4})', text)
    if qualifier not in QUALIFIERS and qualifier != 'range':
        raise ValueError(f'unknown date qualifier: {qualifier}')
    if not text.isascii() and not span:
        raise ValueError(f'unrecognised date: {text!r}')
    if '0000' in text or (span and span[1] > span[2]):
        raise ValueError(f'invalid year or reversed range: {text}')
    if (qualifier == 'range' and not span) or (span and qualifier not in ('range', 'exact')):
        raise ValueError(f'inconsistent date qualifier: {qualifier}')
    prefix = QUALIFIERS.get(qualifier, '')

    m = re.fullmatch(r'(\d{1,2})[/-](\d{1,2})[/-](\d{4})', text)
    if m:
        day, month, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
        return prefix + _day_month_year(day, month, year)

    m = re.fullmatch(r'(\d{4})-(\d{2})-(\d{2})', text)
    if m:
        year, month, day = int(m.group(1)), int(m.group(2)), int(m.group(3))
        return prefix + _day_month_year(day, month, year)

    m = re.fullmatch(r'(\d{4})', text)
    if m:
        return f'{prefix}{m.group(1)}'

    # Explicit range: "1893-1895"
    m = re.fullmatch(r'(\d{4})\s*[–-]\s*(\d{4})', text)
    if m:
        return f'BET {m.group(1)} AND {m.group(2)}'

    raise ValueError(f'unrecognised date: {text!r}')


def _xref(identifier: str) -> str:
    """GEDCOM only accepts letters, digits and underscores inside @...@."""
    return '@' + re.sub(r'[^A-Za-z0-9_]', '', identifier) + '@'


def _clean(text: str) -> str:
    """GEDCOM 5.5.1 does not like line breaks inside values."""
    return ' '.join(str(text).split())


def _gedcom_name(person: dict) -> str:
    """Only the recorded surname goes between slashes. It is never inferred from the last word of the name."""
    name = _clean(person['name'])
    surname = _clean(person.get('surname', ''))
    if not surname or '/' in name:
        return name
    return f"{name.removesuffix(f' {surname}')} /{surname}/"


def validate(data: dict) -> list[str]:
    """Return the list of problems found. An empty list means valid."""
    return validate_family(data, gedcom_date)


def generate(data: dict, *, confirmed_only: bool = False) -> str:
    problems = validate(data)
    if problems:
        raise ValueError('\n'.join(problems))
    people = data['people']
    families = data.get('families', [])
    sources = data.get('sources', [])

    claims = evidence(data)
    source_index = {s['id']: s for s in sources}

    def state(child, parent):
        return relationship(claims.get((child, parent), []), source_index)

    # GEDCOM connects each child to the whole union. Never silently add an
    # unverified second parent when a strict export was requested.
    if confirmed_only:
        families = [dict(f, children=[
            c for c in f.get('children', [])
            if all(state(c, f[r]) == 'documented' for r in ROLES if f.get(r))
        ]) for f in families]
        families = [f for f in families if f['children'] or f.get('marriage')]

    child_family_of: dict[str, str] = {}
    spouse_families_of: dict[str, list[str]] = {}
    for family in families:
        for child in family.get('children', []):
            child_family_of[child] = family['id']
        for key in ('husband_id', 'wife_id'):
            if family.get(key):
                spouse_families_of.setdefault(family[key], []).append(family['id'])

    lines: list[str] = [
        '0 HEAD',
        '1 SOUR genealogia-pt',
        '2 VERS 1.0',
        '2 NAME Genealogia PT',
        '1 GEDC',
        '2 VERS 5.5.1',
        '2 FORM LINEAGE-LINKED',
        '1 CHAR UTF-8',
    ]

    for source in sources:
        lines.append(f'0 {_xref("S" + str(source["id"]))} SOUR')
        if source.get('title'):
            lines.append(f'1 TITL {_clean(source["title"])}')
        if source.get('author'):
            lines.append(f'1 AUTH {_clean(source["author"])}')
        if source.get('publication'):
            lines.append(f'1 PUBL {_clean(source["publication"])}')
        if source.get('note'):
            lines.append(f'1 NOTE {_clean(source["note"])}')

    for person in people:
        lines.append(f'0 {_xref(person["id"])} INDI')
        lines.append(f'1 NAME {_gedcom_name(person)}')
        if person.get('sex') in ('M', 'F'):
            lines.append(f'1 SEX {person["sex"]}')
        for event in person.get('events', []):
            lines.append(f'1 {event["gedcom"]}')
            if event.get('date'):
                lines.append(f'2 DATE {gedcom_date(event["date"], event.get("qualifier", "exact"))}')
            if event.get('place'):
                lines.append(f'2 PLAC {_clean(event["place"])}')
            if event.get('source'):
                lines.append(f'2 SOUR {_xref("S" + str(event["source"]))}')
                if event.get('page'):
                    lines.append(f'3 PAGE {_clean(event["page"])}')
        if person['id'] in child_family_of:
            lines.append(f'1 FAMC {_xref(child_family_of[person["id"]])}')
        for family_id in spouse_families_of.get(person['id'], []):
            lines.append(f'1 FAMS {_xref(family_id)}')

    for family in families:
        lines.append(f'0 {_xref(family["id"])} FAM')
        if family.get('husband_id'):
            lines.append(f'1 HUSB {_xref(family["husband_id"])}')
        if family.get('wife_id'):
            lines.append(f'1 WIFE {_xref(family["wife_id"])}')
        for child in family.get('children', []):
            lines.append(f'1 CHIL {_xref(child)}')
        for child in family.get('children', []):
            for role in ROLES:
                parent = family.get(role)
                if not parent:
                    continue
                lines.append(f'1 NOTE Filiação {child} / {parent} [{state(child, parent)}]')
                for ref in claims.get((child, parent), []):
                    lines.append(f'1 SOUR {_xref("S" + ref["source"])}')
                    lines.append(f'2 PAGE {_clean(ref["page"])}')
                    lines.append(f'2 NOTE {child} / {parent} [{ref["kind"]}]')
        marriage = family.get('marriage') or {}
        if marriage:
            lines.append('1 MARR')
            if marriage.get('date'):
                lines.append(f'2 DATE {gedcom_date(marriage["date"], marriage.get("qualifier", "exact"))}')
            if marriage.get('place'):
                lines.append(f'2 PLAC {_clean(marriage["place"])}')
            if marriage.get('source'):
                lines.append(f'2 SOUR {_xref("S" + str(marriage["source"]))}')
                if marriage.get('page'):
                    lines.append(f'3 PAGE {_clean(marriage["page"])}')

    lines.append('0 TRLR')
    return '\r\n'.join(lines) + '\r\n'


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description='Generate GEDCOM 5.5.1 from JSON.')
    parser.add_argument('source', type=Path, help='family JSON file')
    parser.add_argument('--out', type=Path, default=None, help='output .ged file')
    parser.add_argument('--check', action='store_true', help='validate without writing')
    parser.add_argument('--confirmed-only', action='store_true',
                        help='omit child links unless all listed parents are documented')
    args = parser.parse_args(argv)

    data = json.loads(args.source.read_text(encoding='utf-8'))
    problems = validate(data)
    if problems:
        for p in problems:
            print(f'ERROR: {p}', file=sys.stderr)
        return 1

    ged = generate(data, confirmed_only=args.confirmed_only)
    if args.check:
        print(f'{args.source}: {len(data["people"])} people, '
              f'{len(data.get("families", []))} families, no problems')
        return 0

    destination = args.out or args.source.with_suffix('.ged')
    if destination.exists() and destination.samefile(args.source):
        parser.error('the output would replace the input')
    destination.write_text(ged, encoding='utf-8', newline='')
    print(f'wrote {destination} ({len(ged)} bytes)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
