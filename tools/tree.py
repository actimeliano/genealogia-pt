#!/usr/bin/env python3
"""Generate a family's tree as a single HTML file that opens without internet.

Usage:
    python tools/tree.py exemplos/familia.json -o exemplos/arvore.html
    python tools/tree.py minha-familia.json -o arvore.html --root P-0007
    python tools/tree.py minha-familia.json -o arvore.html --include-living

The file has three views (fan, cards and timeline), with the CSS and
JavaScript embedded and no external requests. There is no map: the schema does not
store coordinates and no latitude is invented.

Parentage is assessed per child and parent. A person's own events do not prove
either link. The default HTML is a filtered draft for review. --include-living
creates a private copy, including transcriptions and unreviewed sources.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import re
import sys
from html import escape as esc
from pathlib import Path

if __package__:
    from .gedcom import gedcom_date, validate
    from .kinship import evidence, relationship
else:
    from gedcom import gedcom_date, validate
    from kinship import evidence, relationship

ROOT = Path(__file__).resolve().parent.parent
LIVING_LIMIT = 110
GENERATIONS = 4

LEVELS = ('image', 'record', 'catalog', 'information', 'blocked')
WEIGHT = {'image': 0, 'record': 1, 'catalog': 2, 'information': 3, 'blocked': 4}
STATUS_CLASSES = {'documented': 'status--documented', 'probable': 'status--probable',
           'hypothesis': 'status--hypothesis'}
# Portuguese labels for the status values, as shown on the page.
STATUS_LABELS = {'documented': 'documentado', 'probable': 'provável', 'hypothesis': 'hipótese',
                 'conflict': 'em conflito'}
# Level words as written in Portuguese source notes ("Nível: registo"), as regex fragments.
NOTE_LEVELS = {'image': 'imagem', 'record': 'registo', 'catalog': 'cat[áa]logo',
               'information': 'informa[çc][ãa]o', 'blocked': 'bloqueado'}
# Portuguese level labels shown on the cards.
LEVEL_LABELS = {'image': 'imagem', 'record': 'registo', 'catalog': 'catálogo',
                'information': 'informação', 'blocked': 'bloqueado'}

RE_LEVEL = re.compile(
    r'n[íi]vel\s*:?\s*\**\s*(imagem|registo|cat[áa]logo|informa[çc][ãa]o|bloqueado)', re.I)
RE_URL = re.compile(r'https?://[^\s<>)\]]+')
RE_DATE = re.compile(r'(?P<dia>\d{1,2})[/-](?P<mes>\d{1,2})[/-](?P<ano>\d{4})')
RE_ISO = re.compile(r'(?P<ano>\d{4})-(?P<mes>\d{2})-(?P<dia>\d{2})')
RE_RANGE = re.compile(r'(?P<de>\d{4})\s*[–-]\s*(?P<ate>\d{4})')
RE_YEAR = re.compile(r'(?P<ano>\d{4})')
MONTHS = ('janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho',
         'agosto', 'setembro', 'outubro', 'novembro', 'dezembro')
QUALIFIERS = {'exact': '', 'approximate': 'cerca de ', 'before': 'antes de ',
                  'after': 'depois de ', 'range': ''}


def read_date(text: str, qualifier: str = 'exact') -> tuple[int | None, int | None, str]:
    """Return (first year, last year, readable text) of a schema date."""
    text = (text or '').strip()
    if not text:
        return None, None, ''
    prefix = QUALIFIERS.get(qualifier, '')
    match = RE_RANGE.fullmatch(text)
    if match:
        return int(match['de']), int(match['ate']), f"{match['de']}–{match['ate']}"
    match = RE_DATE.fullmatch(text) or RE_ISO.fullmatch(text)
    if match:
        year, month, day = int(match['ano']), int(match['mes']), int(match['dia'])
        if 1 <= month <= 12:
            return year, year, f'{prefix}{day:02d}/{month:02d}/{year}'
        return year, year, f'{prefix}{year}'
    match = RE_YEAR.fullmatch(text)
    if match:
        year = int(match['ano'])
        return year, year, f'{prefix}{year}'
    return None, None, f'{prefix}{text}'


def event(person: dict, types: tuple[str, ...]) -> dict | None:
    for current in person.get('events', []):
        if current.get('type') in types:
            return current
    return None


def years(person: dict, types: tuple[str, ...]) -> tuple[int | None, int | None]:
    found = event(person, types)
    if not found or not found.get('date'):
        return None, None
    first, last, _ = read_date(found['date'], found.get('qualifier', 'exact'))
    return first, last


def upper_date(fact: dict) -> tuple[int, int, int] | None:
    """Conservative upper bound. An open or approximate date has no safe end."""
    value = fact.get('date', '').strip()
    qualifier = fact.get('qualifier', 'exact')
    if not value or qualifier in ('after', 'approximate'):
        return None
    try:
        gedcom_date(value, qualifier)
    except ValueError:
        return None
    match = RE_DATE.fullmatch(value) or RE_ISO.fullmatch(value)
    if match:
        return (int(match['ano']), int(match['mes']), int(match['dia']))
    _, end, _ = read_date(value, qualifier)
    return (end, 12, 31) if end else None


def born_before_limit(person: dict, today: dt.date) -> bool:
    limit = (today.year - LIVING_LIMIT, today.month, today.day)
    bounds = [upper_date(f) for f in person.get('events', [])
              if f['type'] in ('birth', 'baptism')]
    return bool(bounds) and all(end and end < limit for end in bounds)


def deceased(person: dict, family: dict, today: dt.date) -> bool:
    if person.get('private'):
        return False
    facts = person.get('events', [])
    deaths = [f for f in facts if f['type'] in ('death', 'burial')]
    if deaths:
        now = (today.year, today.month, today.day)
        ends = [upper_date(f) for f in deaths]
        if not all(end and end <= now for end in ends):
            return False
        for birth in facts:
            if birth['type'] not in ('birth', 'baptism'):
                continue
            raw = birth.get('date', '').strip()
            if not raw or birth.get('qualifier') == 'before':
                continue
            first = read_date(raw)[0]
            match = RE_DATE.fullmatch(raw) or RE_ISO.fullmatch(raw)
            earliest = ((first, int(match['mes']), int(match['dia'])) if match else
                        (first, 1, 1))
            if not first or earliest > min(ends):
                return False
            if birth.get('qualifier') == 'after' and (
                    earliest if match else (first, 12, 31)) >= min(ends):
                return False
        return any(family['sources'].get(f.get('source'), {}).get('level') == 'image'
                   for f in deaths) or born_before_limit(person, today)
    if any(f['type'] in ('birth', 'baptism') for f in facts):
        return born_before_limit(person, today)
    # No birth data of their own. Only use a child's date if the link was
    # actually documented, or if both the indexed claim and age were reviewed.
    if any(f.get('date') and (not upper_date(f) or upper_date(f)[0] >= today.year - LIVING_LIMIT)
           for f in facts):
        return False
    return any(born_before_limit(family['people'][child], today)
               and not family['people'][child].get('private')
               and (link_status(family, child, person['id']) == 'documented'
                    or (person.get('historical') is True
                        and link_status(family, child, person['id']) != 'conflict'))
               for child in family['children'].get(person['id'], ()))


def source_level(source: dict | None) -> str | None:
    if not source:
        return None
    if source.get('level') in LEVELS:
        return source['level']
    match = RE_LEVEL.search(source.get('note', ''))
    if not match:
        return None
    word = match.group(1).lower()
    for level, label in NOTE_LEVELS.items():
        if re.fullmatch(label, word):
            return level
    return None


def status(person: dict, sources: dict) -> str:
    best = len(LEVELS)
    for fact in person.get('events', []):
        level = source_level(sources.get(fact.get('source')))
        if level in WEIGHT:
            best = min(best, WEIGHT[level])
    if best == 0:
        return 'documented'
    return 'hypothesis'


def note_url(source: dict | None) -> str:
    match = RE_URL.search((source or {}).get('note', ''))
    return match.group().rstrip('.,;') if match else ''


def link_status(family: dict, child: str, parent: str) -> str:
    return relationship(family['evidence'].get((child, parent), []), family['sources'])


def model(data: dict) -> dict:
    """Relationship indexes, so they are not recomputed in every view."""
    family = {'evidence': evidence(data), 'private_view': False,
              'people': {p['id']: p for p in data['people']},
               'sources': {f['id']: f for f in data.get('sources') or []},
               'father': {}, 'mother': {}, 'children': {}, 'spouses': {}, 'siblings': {}}
    for union in data.get('families') or []:
        if union.get('marriage') and union.get('husband_id') and union.get('wife_id'):
            family['spouses'].setdefault(union['husband_id'], []).append(union['wife_id'])
            family['spouses'].setdefault(union['wife_id'], []).append(union['husband_id'])
        children = list(union.get('children') or [])
        for parent_id in (union.get('husband_id'), union.get('wife_id')):
            if parent_id:
                family['children'].setdefault(parent_id, []).extend(children)
        for child in children:
            if union.get('husband_id'):
                family['father'][child] = union['husband_id']
            if union.get('wife_id'):
                family['mother'][child] = union['wife_id']
            family['siblings'][child] = [other for other in children if other != child]
    for key in ('children', 'siblings', 'spouses'):
        for person, items_ in family[key].items():
            family[key][person] = list(dict.fromkeys(items_))
    return family


def visible(family: dict, today: dt.date, include_living: bool = False) -> tuple[list[str], int]:
    """The people who may appear, in identifier order, and how many were left out."""
    kept = []
    for identifier in sorted(family['people']):
        person = family['people'][identifier]
        if include_living or deceased(person, family, today):
            kept.append(identifier)
    return kept, len(family['people']) - len(kept)


def ancestors(family: dict, root: str, generations: int = GENERATIONS) -> dict[int, str]:
    """Ahnentafel numbering: 1 is the root, the father is 2n, the mother 2n+1."""
    slots = {1: root}
    for generation in range(1, generations + 1):
        for slot in range(2 ** generation, 2 ** (generation + 1)):
            child = slots.get(slot // 2)
            if not child:
                continue
            father = family['father'].get(child) if slot % 2 == 0 else family['mother'].get(child)
            if father:
                slots[slot] = father
    return slots


def choose_root(family: dict, show: list[str], requested: str | None) -> str:
    if requested:
        return requested
    order = {identifier: position for position, identifier in enumerate(show)}
    return min(show, key=lambda pid: (-len(ancestors(family, pid)), order[pid]))


def name(person: dict) -> str:
    given = person['name'].strip()
    surname = person.get('surname', '').strip()
    if not surname or given.endswith(' ' + surname) or given == surname:
        return given
    return f'{given} {surname}'


# --------------------------------------------------------------------------- fan

def _point(angle: float, radius: float, center_x: float, center_y: float) -> str:
    return f'{center_x + radius * math.cos(angle):.1f} {center_y + radius * math.sin(angle):.1f}'


def _slice(inner: float, outer: float, a0: float, a1: float,
           center_x: float, center_y: float) -> str:
    wide = 1 if (a1 - a0) > math.pi + 1e-9 else 0
    return ('M ' + _point(a0, inner, center_x, center_y)
            + ' L ' + _point(a0, outer, center_x, center_y)
            + f' A {outer:.1f} {outer:.1f} 0 {wide} 1 {_point(a1, outer, center_x, center_y)}'
            + ' L ' + _point(a1, inner, center_x, center_y)
            + f' A {inner:.1f} {inner:.1f} 0 {wide} 0 ' + _point(a0, inner, center_x, center_y)
            + ' Z')


def _branch(slot: int, generation: int) -> str:
    """One side, one colour: the left half of the fan is the father, the right is the mother."""
    if generation == 0:
        return 'branch-0'
    return 'branch-0' if (slot - 2 ** generation) * 2 < 2 ** generation else 'branch-1'


def fan(family: dict, root: str, show: list[str], width: int = 780) -> str:
    """The fan of ancestors, in SVG generated here: no borrowed chart.

    The line of a slice says what is known about the link to the child one
    generation below, not about the person's record: it is the child's entry that names them as
    father or mother, and it is that entry that has to be read.
    """
    slots = ancestors(family, root)
    for slot in sorted(slots):
        if slots[slot] not in show or (slot > 1 and slot // 2 not in slots):
            del slots[slot]
    radius0, step = 54.0, 64.0
    center_x, center_y = width / 2, 356.0
    pieces = [f'<svg class="fan" viewBox="0 0 {width} 380" role="img" '
             'aria-label="Leque dos ascendentes">']
    for slot in sorted(slots):
        generation = slot.bit_length() - 1
        if generation == 0:
            continue
        person = family['people'][slots[slot]]
        if person['id'] not in show:
            continue
        wide = 2 ** generation
        a0 = math.pi + math.pi * (slot - wide) / wide
        a1 = math.pi + math.pi * (slot - wide + 1) / wide
        inner = radius0 + step * (generation - 1)
        outer = radius0 + step * generation
        link = link_status(family, slots[slot // 2], slots[slot])
        pieces.append(
            f'<path class="slice {link} {_branch(slot, generation)}" '
            f'd="{_slice(inner, outer, a0, a1, center_x, center_y)}">'
            f'<title>{esc(name(person))} — ligação {STATUS_LABELS[link]}</title></path>')
        angle = (a0 + a1) / 2
        radius = (inner + outer) / 2
        space = 2 * math.pi * radius / wide
        limit = max(6, int(space / 6.4))
        text = name(person)
        text = text if len(text) <= limit else text[:limit - 1].rstrip() + '…'
        if space >= 42:
            pieces.append(f'<text class="name-in-fan" x="{center_x + radius * math.cos(angle):.1f}" '
                         f'y="{center_y + radius * math.sin(angle):.1f}">{esc(text)}</text>')

    person = family['people'][root]
    card = status(person, family['sources'])
    pieces.append(f'<circle class="root branch-0 {card}" cx="{center_x:.1f}" '
                 f'cy="{center_y:.1f}" r="{radius0:.1f}"><title>{esc(name(person))} — '
                 f'ficha {STATUS_LABELS[card]}</title></circle>')
    pieces.append(f'<text class="name-in-root" x="{center_x:.1f}" y="{center_y:.1f}">'
                 f'{esc(name(person))}</text>')
    pieces.append('</svg>')
    return '\n'.join(pieces)


LEGEND_STATUSES = (
    ('documented', 'linha cheia', 'o assento foi lido na imagem.'),
    ('probable', 'linha tracejada', 'há indícios de pelo menos dois originais independentes.'),
    ('conflict', 'linha dupla interrompida', 'há uma contradição por resolver.'),
    ('hypothesis', 'linha pontilhada', 'a prova da filiação é insuficiente.'),
)


def legend() -> str:
    lines = ''.join(
        f'<li><span class="sample {status_}"></span><b>{STATUS_LABELS[status_]}</b>: {label} — {text}</li>'
        for status_, label, text in LEGEND_STATUSES)
    branches = ''.join(
        f'<li><span class="sample branch-{index}"></span>{label}</li>'
        for index, label in enumerate(('lado do pai', 'lado da mãe')))
    return (f'<div class="legend"><h3>Como ler as linhas</h3><ul>{lines}</ul>'
            f'<h3>Como ler as cores</h3><ul class="branches">{branches}</ul>'
            '<p class="small">Uma cor por ramo; a linha diz o que se sabe. Um leque bonito '
            'que esconda a diferença entre um batismo e um boato de família é um defeito.</p></div>')


# --------------------------------------------------------------------------- cards

def _fact(family: dict, fact: dict) -> str:
    source = family['sources'].get(fact.get('source'))
    level = source_level(source)
    _, _, date_text = read_date(fact.get('date', ''), fact.get('qualifier', 'exact'))
    if not family['private_view'] and not (source or {}).get('public'):
        source = None
        fact = {'type': fact['type']}
    citation = esc((source or {}).get('title') or 'sem referência pública')
    if fact.get('page'):
        citation += f"<br>{esc(fact['page'])}"
    fact_status = esc(LEVEL_LABELS[level] if level else 'sem nível')
    link = note_url(source)
    if link:
        citation += (f'<br><a class="source-link" href="{esc(link)}">'
                    f'{esc(link.split("//")[-1][:46])}</a>')
    return (f'<tr><th>{esc(EVENT_LABELS.get(fact.get("type", ""), fact.get("type", "")).capitalize())}</th>'
            f'<td>{esc(date_text) or "sem data"}</td>'
            f'<td>{esc(fact.get("place", "")) or "sem lugar"}</td>'
            f'<td class="citation">{citation}<br><span class="level">{fact_status}</span></td></tr>')


def _relatives(family: dict, show: list[str], key: str, person_id: str, label: str) -> str:
    targets = family[key].get(person_id) or []      # father and mother are single values; the rest are lists
    if isinstance(targets, str):
        targets = [targets]
    names = [family['people'][other] for other in targets if other in show]
    if not names:
        return ''
    def item(other):
        target = other['id']
        label = f'<a href="#{esc(target)}">{esc(name(other))}</a>'
        if key in ('father', 'mother', 'children'):
            child, parent = (target, person_id) if key == 'children' else (person_id, target)
            label += ' · ' + STATUS_LABELS[link_status(family, child, parent)]
            for ref in family['evidence'].get((child, parent), []):
                source = family['sources'][ref['source']]
                if family['private_view'] or source.get('public'):
                    title = source.get('title') or ref['source']
                    label += f'<br><small>{esc(title)} · {esc(ref["page"])}</small>'
                if family['private_view'] and ref.get('transcription'):
                    label += f'<blockquote>{esc(ref["transcription"])}</blockquote>'
        return f'<li>{label}</li>'

    items = ''.join(item(other) for other in names)
    return f'<div class="relatives"><h4>{label}</h4><ul>{items}</ul></div>'


NO_RELATIVES = '<p class="empty">Sem parentes neste ficheiro.</p>'
SEXES = {'M': 'homem', 'F': 'mulher', 'U': 'sexo não indicado'}
# Event types stored in the family JSON, with the Portuguese label shown on the card.
EVENT_LABELS = {'birth': 'nascimento', 'baptism': 'batismo', 'marriage': 'casamento',
                'death': 'óbito', 'burial': 'sepultura', 'exposure': 'exposição', 'other': 'outro'}


def cards(family: dict, show: list[str]) -> str:
    pieces = []
    for person_id in show:
        person = family['people'][person_id]
        person_status = status(person, family['sources'])
        facts = ''.join(_fact(family, fact) for fact in person.get('events', []))
        table = (f'<table class="facts"><caption>Factos</caption><thead><tr><th>Acto</th>'
                  f'<th>Data</th><th>Lugar</th><th>Citação e nível</th></tr></thead>'
                  f'<tbody>{facts}</tbody></table>' if facts
                  else '<p class="empty">Sem factos documentados. É uma ficha sem prova.</p>')
        relatives_html = ''.join((
            _relatives(family, show, 'father', person_id, 'Pai'),
            _relatives(family, show, 'mother', person_id, 'Mãe'),
            _relatives(family, show, 'spouses', person_id, 'Cônjuge'),
            _relatives(family, show, 'children', person_id, 'Filhos'),
            _relatives(family, show, 'siblings', person_id, 'Irmãos'))
        ) or NO_RELATIVES
        pieces.append(
            f'<article class="card" id="{esc(person_id)}">'
            f'<h3>{esc(name(person))} <span class="status {STATUS_CLASSES[person_status]}">'
            f'{STATUS_LABELS[person_status]}</span></h3>'
            f'<p class="small">{esc(person_id)} · {esc(SEXES.get(person.get("sex"), "sexo não indicado"))}</p>'
            f'{table}<div class="relatives-row">{relatives_html}</div></article>')
    return '\n'.join(pieces)


# --------------------------------------------------------------------------- timeline

def last_year(person: dict) -> int | None:
    """The last year in which there is a document about this person."""
    known_years = [read_date(fact.get('date', ''), fact.get('qualifier', 'exact'))[1]
                       for fact in person.get('events', [])]
    return max((year for year in known_years if year), default=None)


def timeline(family: dict, show: list[str]) -> tuple[str, str]:
    """Return (html of the list of lives, html of the year control).

    The bar of someone with no known death ends at the last year in which there is a
    document: a bar running to the end of the axis would say the person was living there.
    """
    births = [years(family['people'][pid], ('birth', 'baptism'))[0] for pid in show]
    with_date = [year for year in births if year]
    if not with_date:
        return '<p class="empty">Nenhuma pessoa desta árvore tem data de nascimento.</p>', ''
    start = min(with_date) - 2
    last = [last_year(family['people'][pid]) for pid in show]
    end = max([year for year in last if year] + with_date) + 2
    wide = max(1, end - start)

    lines, undated = [], []
    for person_id in show:
        person = family['people'][person_id]
        first, _ = years(person, ('birth', 'baptism'))
        _, death = years(person, ('death', 'burial'))
        if not first:
            undated.append(f'<li><a href="#{esc(person_id)}">{esc(name(person))}</a></li>')
            continue
        left = (first - start) / wide * 100
        right = ((death or last_year(person) or first) - start) / wide * 100
        width = max(0.6, right - left)
        person_status = status(person, family['sources'])
        lines.append(
            f'<li class="life {person_status}" data-birth="{first}" '
            f'data-death="{death or ""}" data-name="{esc(name(person))}">'
            f'<a class="who" href="#{esc(person_id)}">{esc(name(person))}</a>'
            f'<span class="bar bar--{person_status}"><span style="left:{left:.2f}%;'
            f'width:{width:.2f}%"></span></span>'
            f'<span class="dates">{first}–{death or "?"}</span></li>')

    control = (f'<div class="control"><label for="year">Ano</label>'
                f'<input type="range" id="year" min="{start}" max="{end}" value="{max(with_date)}" '
                f'step="1"><output id="year-output">{max(with_date)}</output>'
                '<p id="who-lived" class="small"></p></div>')
    items_ = f'<ol class="lives">{"".join(lines)}</ol>'
    if undated:
        items_ += ('<h3>Sem datas conhecidas</h3><p class="small">Não aparecem no '
                  f'controlo do ano porque não se sabe quando viveram.</p><ul>{"".join(undated)}</ul>')
    return items_, control


# --------------------------------------------------------------------------- page

CSS = """
:root{--paper:#f8f3e8;--paper-high:#fffdf8;--ink:#1f1913;--ink-faint:#6f6252;
--blue:#1c3f6e;--seal:#96271c;--ochre:#8a6122;--green:#46543a;--line:#d8cbb2;
--serif:"Iowan Old Style","Palatino Linotype","Book Antiqua",Palatino,Georgia,serif;
--sans:ui-sans-serif,system-ui,"Segoe UI",Roboto,Arial,sans-serif;
--mono:ui-monospace,Consolas,"Liberation Mono",monospace}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:1rem/1.55 var(--serif)}
header.header-bar{padding:1.5rem 1.2rem .9rem;border-bottom:1px solid var(--line)}
header.header-bar h1{margin:0 0 .3rem;font-size:1.45rem}
header.header-bar p{margin:.15rem 0 0;color:var(--ink-faint);font-family:var(--sans);font-size:.82rem}
nav.views{display:flex;flex-wrap:wrap;gap:.4rem;padding:.9rem 1.2rem}
nav.views button{font:inherit;font-family:var(--sans);font-size:.85rem;cursor:pointer;
background:var(--paper-high);color:var(--blue);border:1px solid var(--line);
border-radius:2px;padding:.4rem .8rem}
nav.views button[aria-selected=true]{background:var(--blue);color:var(--paper-high);border-color:var(--blue)}
main{padding:0 1.2rem 2.5rem;max-width:64rem}
section[hidden]{display:none}
h2{font-size:1.1rem;margin:1.6rem 0 .6rem}
h3{font-size:1rem;margin:0 0 .2rem}
h4{margin:0 0 .1rem;font-size:.78rem;text-transform:uppercase;letter-spacing:.04em;
color:var(--ink-faint);font-family:var(--sans)}
a{color:var(--blue)}
.small{font-family:var(--sans);font-size:.78rem;color:var(--ink-faint)}
.empty{font-family:var(--sans);font-size:.85rem;color:var(--ink-faint);font-style:italic}
/* fan */
.fan{width:100%;height:auto;max-width:46rem;display:block}
.slice,.root{stroke:var(--ink);stroke-width:1.4;fill-opacity:.9;stroke-linejoin:round}
.slice.probable,.root.probable{stroke-dasharray:7 4}
.slice.hypothesis,.root.hypothesis{stroke-dasharray:2 3;fill-opacity:.55}
.name-in-fan{font:600 11px var(--sans);fill:var(--paper-high);text-anchor:middle;
dominant-baseline:middle;pointer-events:none}
.name-in-root{font:600 11px var(--sans);fill:var(--paper-high);text-anchor:middle;
dominant-baseline:middle;pointer-events:none}
.branch-0{fill:#1c3f6e}.branch-1{fill:#96271c}
.legend{margin-top:1rem;border-top:1px solid var(--line);padding-top:.8rem}
.legend ul{list-style:none;margin:0 0 .8rem;padding:0;display:flex;flex-wrap:wrap;gap:.2rem 1.4rem;
font-family:var(--sans);font-size:.82rem}
.legend .sample{display:inline-block;width:2.2rem;height:0;border-top:2.5px solid var(--ink);
vertical-align:middle;margin-right:.4rem}
.legend .sample.probable{border-top-style:dashed}
.legend .sample.hypothesis{border-top-style:dotted}
.legend .sample.branch-0,.legend .sample.branch-1{height:11px;border:0;border-radius:2px}
/* cards */
.card{background:var(--paper-high);border:1px solid var(--line);border-radius:2px;
padding:.9rem 1rem;margin:0 0 .9rem}
.status{font-family:var(--sans);font-size:.7rem;text-transform:uppercase;letter-spacing:.05em;
padding:.12rem .45rem;border-radius:2px;border:1px solid;vertical-align:middle}
.status--documented{color:var(--blue);border-color:var(--blue)}
.status--probable{color:var(--seal);border-color:var(--seal)}
.status--hypothesis{color:var(--ochre);border-color:var(--ochre)}
table.facts{width:100%;border-collapse:collapse;margin:.6rem 0;font-family:var(--sans);font-size:.82rem}
table.facts caption{text-align:left;font-size:.78rem;color:var(--ink-faint);padding-bottom:.2rem}
table.facts th,table.facts td{text-align:left;vertical-align:top;padding:.35rem .5rem;
border-top:1px solid var(--line)}
table.facts th{font-weight:600;white-space:nowrap}
.citation{max-width:22rem}
.citation .level{font-family:var(--mono);font-size:.72rem;color:var(--ink-faint)}
.relatives-row{display:flex;flex-wrap:wrap;gap:.4rem 1.6rem}
.relatives ul{list-style:none;margin:0;padding:0;font-family:var(--sans);font-size:.84rem}
/* timeline */
.control{display:flex;flex-wrap:wrap;align-items:center;gap:.6rem;font-family:var(--sans);
font-size:.85rem;margin:.4rem 0 1rem}
.control input[type=range]{flex:1 1 18rem;accent-color:var(--blue)}
.control output{font-family:var(--mono);font-weight:700;min-width:3.4rem}
.control p{flex:1 0 100%;margin:0}
.lives{list-style:none;margin:0;padding:0}
.life{display:flex;align-items:center;gap:.6rem;padding:.18rem 0;font-family:var(--sans);font-size:.84rem}
.life .who{flex:0 0 12rem;color:var(--ink);text-decoration:none;white-space:nowrap;
overflow:hidden;text-overflow:ellipsis}
.life .bar{position:relative;flex:1 1 auto;height:.7rem;background:var(--line);
border-radius:2px;min-width:6rem}
.life .bar span{position:absolute;top:0;bottom:0;border-radius:2px}
.bar--documented span{background:var(--blue)}
.bar--probable span{background:var(--seal);opacity:.55}
.bar--hypothesis span{background:var(--ochre);opacity:.45}
.life .dates{flex:0 0 5.5rem;text-align:right;color:var(--ink-faint);font-family:var(--mono);font-size:.76rem}
.life.living .who{font-weight:700;color:var(--seal)}
footer{border-top:1px solid var(--line);padding:1.2rem;font-family:var(--sans);
font-size:.78rem;color:var(--ink-faint)}
footer p{margin:.2rem 0}
.slice.conflict{stroke:#f6cb49;stroke-width:4;stroke-dasharray:8 3 2 3}
.legend .sample.conflict{border-top:4px double var(--seal)}
.card,.citation,.relatives{overflow-wrap:anywhere;min-width:0}
@media (max-width:38rem){
main{padding:0 .7rem 2rem}.card{padding:.75rem}
.life{display:grid;grid-template-columns:minmax(0,1fr) auto}
.life .bar{grid-column:1/-1;grid-row:2;min-width:0;overflow:hidden}
.life .dates{grid-column:2;grid-row:1}
table.facts{display:block;overflow-x:auto}
.control input[type=range]{min-width:0}
}
@media print{nav.views{display:none}section[hidden]{display:block}body{background:#fff}}
"""

JS = """
const buttons = [...document.querySelectorAll('nav.views button')];
const views = [...document.querySelectorAll('main section')];
buttons.forEach(button => button.addEventListener('click', () => {
  buttons.forEach(other => other.setAttribute('aria-selected', String(other === button)));
  views.forEach(view => { view.hidden = view.id !== button.dataset.view; });
}));
const year = document.getElementById('year');
if (year) {
  const lives = [...document.querySelectorAll('.life')];
  const output = document.getElementById('year-output');
  const who = document.getElementById('who-lived');
  const joinNames = (names) => names.join(', ');
  const update = () => {
    const value = Number(year.value);
    let bornCount = 0;
    const certain = [];
    const noDeath = [];
    lives.forEach(row => {
      const bornYear = Number(row.dataset.birth);
      const diedYear = Number(row.dataset.death) || 0;
      const born = bornYear <= value;
      row.classList.toggle('living', born && (!diedYear || value <= diedYear));
      if (!born) return;
      bornCount++;
      if (diedYear && value <= diedYear) certain.push(row.dataset.name);
      if (!diedYear) noDeath.push(row.dataset.name);
    });
    output.textContent = String(value);
    const parts = [];
    if (certain.length) parts.push(`vivia${certain.length > 1 ? 'm' : ''} ${joinNames(certain)}`);
    if (noDeath.length) {
      parts.push(`já tinha${noDeath.length > 1 ? 'm' : ''} nascido, sem óbito conhecido, `
        + joinNames(noDeath));
    }
    who.textContent = parts.length
      ? `Em ${value}: ${parts.join('. ')}.`
      : bornCount === lives.length && bornCount ? `Em ${value} já tinham falecido todas as pessoas com nascimento conhecido.`
      : bornCount ? `Em ${value} não há pessoas com vida registada nesse ano.`
      : `Em ${value} nenhuma das pessoas com data conhecida tinha nascido.`;
  };
  year.addEventListener('input', update);
  update();
}
document.querySelectorAll('a[href^="#P-"]').forEach(link => {
  link.addEventListener('click', () => {
    const button = buttons.find(b => b.dataset.view === 'cards');
    if (button) button.click();
  });
});
"""


def page(title: str, body: str, footer: str) -> str:
    return f"""<!doctype html>
<html lang="pt-PT">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="{esc(title)}: árvore de ficheiro único, gerada por tools/tree.py, que abre sem internet.">
<title>{esc(title)}</title>
<style>{CSS}</style>
</head>
<body>
<header class="header-bar">
<h1>{esc(title)}</h1>
<p>Um ficheiro só. Abre sem internet, sem instalar nada e sem conta. O que não está provado, diz que não está.</p>
</header>
<nav class="views" role="tablist" aria-label="Vistas da árvore">
<button role="tab" aria-selected="true" data-view="fan">Leque</button>
<button role="tab" aria-selected="false" data-view="cards">Fichas</button>
<button role="tab" aria-selected="false" data-view="timeline">Linha do tempo</button>
</nav>
<main>
{body}
</main>
<footer>
{footer}
</footer>
<script>{JS}</script>
</body>
</html>
"""


def generate(data: dict, today: dt.date, root: str | None = None,
          include_living: bool = False) -> str:
    problems = validate(data)
    if problems:
        raise ValueError('\n'.join(problems))
    family = model(data)
    family['private_view'] = include_living
    show, omitted = visible(family, today, include_living)
    if not show:
        raise SystemExit('No person can be shown: all are without a death record and younger than '
                         f'{LIVING_LIMIT} years. Use --include-living to see them.')
    if root is not None and root not in family['people']:
        raise SystemExit(f'{root} does not exist in the file.')
    chosen_root = choose_root(family, show, root)
    if chosen_root not in show:
        raise SystemExit(f'{chosen_root}: that root was requested, but the person is living or not in the file.')

    lives_list, control = timeline(family, show)
    body = f"""<section id="fan">
<h2>Leque dos ascendentes de {esc(name(family['people'][chosen_root]))}</h2>
{fan(family, chosen_root, show)}
{legend()}
</section>
<section id="cards" hidden>
<h2>Fichas</h2>
<p class="small">O selo da ficha resume os factos pessoais. A prova de cada filiação aparece junto ao familiar.
Confirme a identidade e a independência das fontes antes de avançar.</p>
{cards(family, show)}
</section>
<section id="timeline" hidden>
<h2>Linha do tempo</h2>
{control}
{lives_list}
</section>"""

    living_note = ('Cópia privada com pessoas potencialmente vivas. Não publicar.' if include_living
                   else f'{omitted} ficha(s) reservada(s). Limite aplicado em {today.isoformat()}: '
                   f'mais de {LIVING_LIMIT} anos ou óbito documentado. Rever antes de publicar.')
    footer = (f'<p>{esc(living_note)}</p>'
              f'<p>Gerado por <code>tools/tree.py</code> a partir do JSON da família, sem '
              f'geocodificação e sem dados inventados. Nenhum pedido externo: o CSS e o '
              f'JavaScript estão neste ficheiro.</p>'
              '<p>Um leque não é uma prova. Abra a ficha, leia a citação, e vá à imagem.</p>')
    title = data.get('title', 'Árvore de família')[:90] if include_living else 'Árvore de família'
    return page(title, body, footer)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description='Generate the family tree as a single HTML file.')
    ap.add_argument('source', type=Path, help='family JSON (see schemas/familia.schema.json)')
    ap.add_argument('-o', '--output', type=Path, help='HTML file to write')
    ap.add_argument('--root', help='person the fan starts from')
    ap.add_argument('--include-living', action='store_true', help='also show people who may be living')
    ap.add_argument('--today', type=dt.date.fromisoformat, default=None,
                    help='reference date for the privacy limit (YYYY-MM-DD)')
    args = ap.parse_args(argv)

    data = json.loads(args.source.read_text(encoding='utf-8'))
    problems = validate(data)
    if problems:
        for problem in problems:
            print(f'ERROR: {problem}', file=sys.stderr)
        return 1

    today = args.today or dt.date.today()
    text = generate(data, today, args.root, args.include_living)
    destination = args.output or args.source.with_suffix('.html')
    if destination.exists() and destination.samefile(args.source):
        ap.error('the output would replace the input')
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(text, encoding='utf-8', newline='\n')
    print(f'wrote {destination} ({len(text.encode("utf-8")) / 1024:.0f} KB, '
          f'{len(data["people"])} people, {len(data.get("families", []))} families)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
