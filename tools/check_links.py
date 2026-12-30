#!/usr/bin/env python3
"""Check whether the addresses in the source directory still open.

A 404 is a failure. A 403, a 429 or a security challenge is a robot being
refused, and proves nothing about the document. And a 200 proves less than it
seems: "A atualizar dados" is a 200.

The checker never changes `checked` or `level`: for each source it reports today's
level, what it observed and the level it proposes. Without `--network` it makes no requests.

Usage:
  python tools/check_links.py                # the plan, without network
  python tools/check_links.py --network      # requests and a report in reports/
  python tools/check_links.py --network --json
"""

from __future__ import annotations

import argparse
import json
import socket
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORTS = ROOT / 'reports'
USER_AGENT = ('Mozilla/5.0 (compatible; GenealogiaPTLinkCheck/1.0; '
          '+https://github.com/TomasVSantos/genealogia-pt)')
PAUSE = 0.4

# What a server says when it refuses programs instead of serving pages.
# "cloudflare" is left out: it appears in the headers of sites that open fine.
ROBOT = ('just a moment', 'checking your browser', 'enable javascript and cookies',
        'pardon our interruption', 'access denied', 'captcha', 'are you a robot',
        'verify you are human', 'unusual traffic', 'cf-mitigated', 'incapsula',
        'verificação de segurança', 'não é um robô')

# A 200 that shows no content. It is not a failure, but it is not a read either.
EMPTY = ('a atualizar dados', 'em manutenção', 'temporariamente indisponível')

# Failures without an HTTP response: the reason decides whether it is a failure or our own uncertainty.
REASONS = {
    'dns': ('real error', 'DNS: the name does not resolve'),
    'timeout': ('unknown', 'timed out'),
    'tls': ('unknown', 'certificate rejected'),
    'refused': ('unknown', 'connection refused'),
    'other': ('unknown', 'no response'),
}


def classify(status: int | None, headers: dict | None = None,
                body: str = '') -> tuple[str, str]:
    """Classify an address as opens, blocked to robots, real error or unknown.

    Pure: makes no requests. `status` is the HTTP code, or None when there was no
    response, in which case `body` holds the reason, a key of `REASONS`.
    """
    if status is None:
        return REASONS.get(body, REASONS['other'])

    text = (body or '').lower()
    # Header names and values: a challenge sometimes shows up only in the name.
    everything = (text + ' ' + ' '.join(f'{k} {v}' for k, v in (headers or {}).items())).lower()

    if status in (401, 403, 429):
        return 'blocked to robots', f'HTTP {status}'
    if 400 <= status < 500:
        return 'real error', f'HTTP {status}'
    mark = next((m for m in ROBOT if m in everything), '')
    if mark:
        return 'blocked to robots', f'HTTP {status} + {mark}'
    if status >= 500:
        return 'unknown', f'HTTP {status}'
    empty = next((v for v in EMPTY if v in text), '')
    if empty:
        return 'unknown', f'HTTP {status} + {empty}'
    return 'opens', f'HTTP {status}'


def propose(classification: str, level: str) -> str | None:
    """The level the observation suggests, or None if there is nothing to change.

    An address that opens does not raise anyone's level: only reading does. A
    block proposes `blocked` because nothing was confirmed, and that is what the
    scale means.
    """
    new = {'real error': 'blocked', 'blocked to robots': 'blocked'}.get(classification)
    return None if new is None or new == level else new


def _safe_url(url: str) -> str:
    """Accents and international host in ASCII; the rest passes as it is."""
    return urllib.parse.quote(urllib.parse.urlsplit(url).geturl(),
                              safe=":/?#[]@!$&'()*+,;=-._~%")


def _reason(error: Exception) -> str:
    cause = getattr(error, 'reason', error)
    if isinstance(cause, ssl.SSLError):
        return 'tls'
    if isinstance(cause, socket.gaierror):
        return 'dns'
    if isinstance(cause, (TimeoutError, socket.timeout)):
        return 'timeout'
    if isinstance(cause, ConnectionRefusedError):
        return 'refused'
    return 'other'


def fetch_url(url: str, timeout: int = 15) -> tuple[int | None, dict, str]:
    """One request, with the body truncated. Only called with `--network`."""
    request = urllib.request.Request(
        _safe_url(url), headers={'User-Agent': USER_AGENT, 'Accept': 'text/html,*/*;q=0.8'})
    try:
        with urllib.request.urlopen(request, timeout=timeout,
                                    context=ssl.create_default_context()) as response:
            return (getattr(response, 'status', 200), dict(response.headers),
                    response.read(4096).decode('utf-8', 'ignore'))
    except urllib.error.HTTPError as error:
        try:
            body = error.read(4096).decode('utf-8', 'ignore')
        except Exception:
            body = ''
        return error.code, dict(error.headers or {}), body
    except Exception as error:
        return None, {}, _reason(error)


def collect(root: Path = ROOT) -> list[dict]:
    sources: list[dict] = []
    for file in sorted((root / 'fontes').glob('*.json')):
        sources.extend(json.loads(file.read_text(encoding='utf-8')))
    return sources


def addresses(sources: list[dict]) -> list[dict]:
    """Keep the original address authoritative. Check each extra URL once."""
    seen = {s['url'] for s in sources}
    result = list(sources)
    for source in sources:
        for i, url in enumerate(source.get('links', []), 1):
            if url not in seen:
                result.append(dict(source, id=f"{source['id']}#link{i}", url=url,
                                   secondary=True))
                seen.add(url)
    return result


def check(sources: list[dict], fetch=fetch_url, pause=PAUSE, notify=None) -> list[dict]:
    """One line per source, with what was observed and what is proposed."""
    lines: list[dict] = []
    for source in sources:
        status, headers, body = fetch(source['url'])
        if pause:
            time.sleep(pause)
        classification, marker = classify(status, headers, body)
        lines.append({
            'id': source['id'], 'url': source['url'], 'level': source['level'],
            'classification': classification, 'status': status, 'marker': marker,
            'proposed': None if source.get('secondary') else propose(classification, source['level']),
        })
        if notify:
            notify(lines[-1])
    return lines


def dropped(lines: list[dict]) -> list[dict]:
    """Sources that had been read and now propose `blocked`: CI turns red."""
    return [line for line in lines
            if line['proposed'] == 'blocked' and line['level'] in ('image', 'record')]


def report(lines: list[dict], day: str) -> str:
    counts: dict[str, int] = {}
    for line in lines:
        counts[line['classification']] = counts.get(line['classification'], 0) + 1
    summary = ', '.join(f'{n} {c}' for c, n in sorted(counts.items()))
    parts = [
        f'# Source addresses, {day}', '', f'{len(lines)} addresses: {summary}.', '',
        'No `checked` and no `level` were changed. The last column is a suggestion.',
        '', '| source | level | classification | status | marker | proposed level |',
        '| --- | --- | --- | --- | --- | --- |',
    ]
    for line in lines:
        parts.append(
            f"| `{line['id']}` | {line['level']} | {line['classification']} | "
            f"{line['status'] or '—'} | {line['marker']} | {line['proposed'] or '—'} |")
    changing = [line for line in lines if line['proposed']]
    parts += ['', '## What needs a decision', '']
    if not changing:
        parts.append('No level changes proposed.')
    unresolved = [line for line in lines if line['classification'] != 'opens' and not line['proposed']]
    if unresolved:
        parts += ['', '## Addresses to review', '']
        for line in unresolved:
            parts.append(f"- `{line['id']}` {line['url']} — {line['marker']}.")
    for line in changing:
        parts.append(f"- `{line['id']}` ({line['level']} → {line['proposed']}): "
                       f"{line['url']} — {line['marker']}.")
    return '\n'.join(parts) + '\n'


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description='Check whether the addresses in the source directory still open.')
    ap.add_argument('--network', action='store_true', help='make the requests (without this, only the plan)')
    ap.add_argument('--json', action='store_true', help='print the results as JSON')
    ap.add_argument('--output', type=Path, help='report (default: reports/links-YYYYMMDD.md)')
    ap.add_argument('--timeout', type=int, default=15, help='seconds per address')
    ap.add_argument('--all-links', action='store_true', help='also check distinct secondary URLs')
    args = ap.parse_args(argv)

    sources = collect()
    if args.all_links:
        sources = addresses(sources)
    if not args.network:
        for source in sources:
            print(f"{source['id']:24} {source['level']:12} {source['url']}")
        print(f'\n{len(sources)} addresses. No request was made: use --network.')
        return 0

    day = time.strftime('%Y-%m-%d')
    lines = check(sources, fetch=lambda url: fetch_url(url, timeout=args.timeout),
                       notify=lambda line: print(
                           f"[{line['classification']}] {line['id']} ({line['marker']})",
                           file=sys.stderr, flush=True))
    text = report(lines, day)
    destination = args.output or REPORTS / f"links-{day.replace('-', '')}.md"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(text, encoding='utf-8')
    print(json.dumps(lines, ensure_ascii=False, indent=2) if args.json else text, end='\n')
    print(f'Report written to {destination}', file=sys.stderr)

    untrusted = sum(1 for line in lines if line['marker'] == 'certificate rejected')
    if untrusted > max(2, len(lines) // 5):
        print(f'{untrusted} addresses rejected the certificate. This usually means the '
              'computer making the requests does not trust the TLS chain (a proxy or '
              'antivirus intercepting it), not twenty dead sites at once. Do not change '
              'any levels before repeating this on a clean network.', file=sys.stderr)

    fallen = dropped(lines)
    if fallen:
        print(f'{len(fallen)} sources at image or record level stopped responding: '
              + ', '.join(line['id'] for line in fallen), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
