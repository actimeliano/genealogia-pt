#!/usr/bin/env python3
"""Minimal MCP server for Genealogia PT.

Transport: stdio, newline-delimited JSON-RPC 2.0 messages.
Uses only the Python standard library, so the MCP SDK does not need to be installed.

Exposes the verified sources, the cases and the method as tools and resources, so that an agent
can consult the directory without copying and pasting it.

Usage:
    python integrations/mcp/genealogia_pt_mcp.py

Registration in an MCP client (generic example):
    {
      "mcpServers": {
        "genealogia-pt": {
          "command": "python",
          "args": ["/path/to/genealogia-pt/integrations/mcp/genealogia_pt_mcp.py"]
        }
      }
    }

This server is read-only. It does not write files, does not access the network, and does not replace checking
the sources: it returns what is in the repository, with the check date of each entry.
"""

from __future__ import annotations

import json
import sys
import unicodedata
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
PROTOCOL_VERSION = '2025-06-18'
NAME = 'genealogia-pt'


# --------------------------------------------------------------------------- data

def _sources() -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for file in sorted((ROOT / 'fontes').glob('*.json')):
        entries.extend(json.loads(file.read_text(encoding='utf-8')))
    return entries


def _sources_by_id() -> dict[str, dict[str, Any]]:
    return {f['id']: f for f in _sources()}


def _cases() -> list[dict[str, str]]:
    cases = []
    for file in sorted((ROOT / 'casos').glob('*.md')):
        if file.stem == 'README':
            continue
        text = file.read_text(encoding='utf-8')
        title = next((l[2:].strip() for l in text.splitlines() if l.startswith('# ')), file.stem)
        cases.append({'slug': file.stem, 'title': title, 'file': str(file)})
    return cases


def _modules() -> list[dict[str, str]]:
    modules = []
    for file in sorted((ROOT / 'metodo').glob('[0-9][0-9]-*.md')):
        text = file.read_text(encoding='utf-8')
        title = next((l[2:].strip() for l in text.splitlines() if l.startswith('# ')), file.stem)
        modules.append({'slug': file.stem, 'title': title, 'file': str(file)})
    return modules


# --------------------------------------------------------------------------- tools

TOOLS = [
    {
        'name': 'list_sources',
        'title': 'List verified sources',
        'description': 'List the verified Portuguese sources, with reading level and date. '
                       'Filter by region and by level.',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'region': {'type': 'string', 'description': 'E.g. Portugal, Madeira, Açores, Lisboa.'},
                'level': {'type': 'string',
                          'enum': ['image', 'record', 'catalog', 'information', 'blocked']},
            },
            'additionalProperties': False,
        },
    },
    {
        'name': 'get_source',
        'title': 'Get a source',
        'description': 'Return the full record of a source: coverage, how to search, access, '
                       'fallback and what was checked.',
        'inputSchema': {
            'type': 'object',
            'required': ['id'],
            'properties': {'id': {'type': 'string', 'description': 'Source identifier.'}},
            'additionalProperties': False,
        },
    },
    {
        'name': 'search_sources',
        'title': 'Search sources',
        'description': 'Search for a term in the name, coverage, search and evidence of the sources.',
        'inputSchema': {
            'type': 'object',
            'required': ['term'],
            'properties': {'term': {'type': 'string'}},
            'additionalProperties': False,
        },
    },
    {
        'name': 'list_modules',
        'title': 'List method modules',
        'description': 'List the thirteen method modules, with title and path.',
        'inputSchema': {'type': 'object', 'properties': {}, 'additionalProperties': False},
    },
    {
        'name': 'get_module',
        'title': 'Get a method module',
        'description': 'Return the full text of a method module (Markdown).',
        'inputSchema': {
            'type': 'object',
            'required': ['slug'],
            'properties': {'slug': {'type': 'string', 'description': 'E.g. 02-territorio.'}},
            'additionalProperties': False,
        },
    },
    {
        'name': 'list_cases',
        'title': 'List cases',
        'description': 'List the real investigations included in the repository.',
        'inputSchema': {'type': 'object', 'properties': {}, 'additionalProperties': False},
    },
    {
        'name': 'get_case',
        'title': 'Get a case',
        'description': 'Return the full text of a case (Markdown), including what remains '
                       'unconfirmed.',
        'inputSchema': {
            'type': 'object',
            'required': ['slug'],
            'properties': {'slug': {'type': 'string', 'description': 'E.g. oleiros, lisboa, ilhas.'}},
            'additionalProperties': False,
        },
    },
]


def _text(content: str) -> dict[str, Any]:
    return {'content': [{'type': 'text', 'text': content}]}


def normalized(value: str) -> str:
    text = unicodedata.normalize('NFD', value.casefold().strip())
    return ''.join(char for char in text if not unicodedata.combining(char))


def tool_list_sources(args: dict[str, Any]) -> dict[str, Any]:
    sources = _sources()
    if args.get('region'):
        sources = [f for f in sources if normalized(f['region']) == normalized(args['region'])]
    if args.get('level'):
        sources = [f for f in sources if f['level'] == args['level']]
    if not sources:
        return _text('No source matches the filters.')
    lines = [f"{len(sources)} fontes:", '']
    for f in sorted(sources, key=lambda x: x['name']):
        lines.append(f"- `{f['id']}` — {f['name']} ({f['region']}, level `{f['level']}`, "
                      f"checked on {f['checked']})")
    return _text('\n'.join(lines))


def tool_get_source(args: dict[str, Any]) -> dict[str, Any]:
    source = _sources_by_id().get(str(args.get('id', '')))
    if not source:
        return _text(f"Source not found: {args.get('id')!r}. Use `list_sources`.")
    parts = [
        f"# {source['name']}",
        f"Identifier: `{source['id']}`",
        f"Region: {source['region']} · Category: {source['category']}",
        f"Reading level: `{source['level']}` · Checked on: {source['checked']}",
        f"Address: {source['url']}",
        '',
        f"Coverage: {source['coverage']}",
        f"How to search: {source['search']}",
        f"Access: {source['access']}",
        f"API: {source['api']}",
        f"If it fails: {source['fallback']}",
        f"What was checked: {source['evidence']}",
    ]
    if source.get('links'):
        parts.append('Links: ' + ' '.join(source['links']))
    return _text('\n'.join(parts))


def tool_search_sources(args: dict[str, Any]) -> dict[str, Any]:
    term = normalized(args.get('term', ''))
    if not term:
        return _text('Provide a term.')
    fields = ('id', 'name', 'coverage', 'search', 'access', 'evidence', 'region', 'category',
              'api', 'url', 'fallback', 'links')
    found = [f for f in _sources() if all(token in normalized(
        ' '.join(str(f.get(c, '')) for c in fields)) for token in term.split())]
    if not found:
        return _text(f'Nothing found for {term!r}.')
    return _text('\n'.join(
        [f"{len(found)} results for {term!r}:", ''] +
        [f"- `{f['id']}` — {f['name']} ({f['region']}, `{f['level']}`)" for f in found]
    ))


def tool_list_modules(_: dict[str, Any]) -> dict[str, Any]:
    return _text('\n'.join(
        [f"{len(_modules())} modules:", ''] +
        [f"- `{m['slug']}` — {m['title']}" for m in _modules()]
    ))


def tool_get_module(args: dict[str, Any]) -> dict[str, Any]:
    slug = str(args.get('slug', ''))
    for module in _modules():
        if module['slug'] == slug:
            return _text(Path(module['file']).read_text(encoding='utf-8'))
    return _text(f"Module not found: {slug!r}. Use `list_modules`.")


def tool_list_cases(_: dict[str, Any]) -> dict[str, Any]:
    return _text('\n'.join(
        [f"{len(_cases())} cases:", ''] +
        [f"- `{c['slug']}` — {c['title']}" for c in _cases()]
    ))


def tool_get_case(args: dict[str, Any]) -> dict[str, Any]:
    slug = str(args.get('slug', ''))
    for case in _cases():
        if case['slug'] == slug:
            return _text(Path(case['file']).read_text(encoding='utf-8'))
    return _text(f"Case not found: {slug!r}. Use `list_cases`.")


HANDLERS = {
    'list_sources': tool_list_sources,
    'get_source': tool_get_source,
    'search_sources': tool_search_sources,
    'list_modules': tool_list_modules,
    'get_module': tool_get_module,
    'list_cases': tool_list_cases,
    'get_case': tool_get_case,
}


# --------------------------------------------------------------------------- resources

def _resources() -> list[dict[str, str]]:
    resources = [
        {'uri': 'genealogia://sources', 'name': 'Source directory',
         'description': 'All verified sources, with level and date.',
         'mimeType': 'application/json'},
        {'uri': 'genealogia://guide', 'name': 'Guia completo',
         'description': 'The single-file guide, in Markdown.',
         'mimeType': 'text/markdown'},
    ]
    for m in _modules():
        resources.append({'uri': f"genealogia://metodo/{m['slug']}", 'name': m['title'],
                         'description': 'Method module.', 'mimeType': 'text/markdown'})
    for c in _cases():
        resources.append({'uri': f"genealogia://casos/{c['slug']}", 'name': c['title'],
                         'description': 'Investigation case.', 'mimeType': 'text/markdown'})
    return resources


def read_resource(uri: str) -> dict[str, Any]:
    if uri == 'genealogia://sources':
        return {'contents': [{'uri': uri, 'mimeType': 'application/json',
                              'text': json.dumps(_sources(), ensure_ascii=False, indent=2)}]}
    if uri == 'genealogia://guide':
        guide = ROOT / 'docs' / 'guia' / 'genealogia-pt-guia.md'
        if not guide.exists():
            return {'contents': [{'uri': uri, 'mimeType': 'text/markdown',
                                  'text': 'The guide has not been generated yet. Run `python tools/build.py`.'}]}
        return {'contents': [{'uri': uri, 'mimeType': 'text/markdown',
                              'text': guide.read_text(encoding='utf-8')}]}
    if uri not in {resource['uri'] for resource in _resources()}:
        raise ValueError(f'unknown resource: {uri}')
    if uri.startswith('genealogia://metodo/'):
        slug = uri.rsplit('/', 1)[-1]
        file = ROOT / 'metodo' / f'{slug}.md'
        if file.exists():
            return {'contents': [{'uri': uri, 'mimeType': 'text/markdown',
                                  'text': file.read_text(encoding='utf-8')}]}
    if uri.startswith('genealogia://casos/'):
        slug = uri.rsplit('/', 1)[-1]
        file = ROOT / 'casos' / f'{slug}.md'
        if file.exists():
            return {'contents': [{'uri': uri, 'mimeType': 'text/markdown',
                                  'text': file.read_text(encoding='utf-8')}]}
    raise ValueError(f'unknown resource: {uri}')


# --------------------------------------------------------------------------- JSON-RPC

def respond(request_id: Any, result: Any) -> dict[str, Any]:
    return {'jsonrpc': '2.0', 'id': request_id, 'result': result}


def error(request_id: Any, code: int, message: str) -> dict[str, Any]:
    return {'jsonrpc': '2.0', 'id': request_id, 'error': {'code': code, 'message': message}}


def handle(request: dict[str, Any]) -> dict[str, Any] | None:
    if (not isinstance(request, dict) or request.get('jsonrpc') != '2.0'
            or not isinstance(request.get('method'), str)
            or type(request.get('id')) not in (str, int, type(None))):
        return error(None, -32600, 'Invalid request')
    if 'id' not in request:
        return None
    method = request['method']
    request_id = request['id']
    params = request.get('params', {})
    if not isinstance(params, dict):
        return error(request_id, -32602, 'Expected a parameter object')

    if method == 'initialize':
        return respond(request_id, {
            'protocolVersion': PROTOCOL_VERSION,
            'capabilities': {'tools': {'listChanged': False}, 'resources': {'listChanged': False}},
            'serverInfo': {'name': NAME, 'version': '1.0.0'},
            'instructions': 'Verified directory of Portuguese genealogy sources, with reading level and '
                            'date. Each entry says what could be read. Use `blocked` '
                            'as a result, not as a failure.',
        })
    if method in ('notifications/initialized', 'notifications/cancelled'):
        return None
    if method == 'ping':
        return respond(request_id, {})
    if method == 'tools/list':
        return respond(request_id, {'tools': TOOLS})
    if method == 'tools/call':
        name = params.get('name')
        handler = HANDLERS.get(name) if isinstance(name, str) else None
        if not handler:
            return error(request_id, -32602, f'ferramenta desconhecida: {name}')
        args = params.get('arguments', {})
        schema = next(t['inputSchema'] for t in TOOLS if t['name'] == name)
        fields = schema['properties']
        if (not isinstance(args, dict) or not set(schema.get('required', [])) <= args.keys()
                or not args.keys() <= fields.keys()
                or any(not isinstance(value, str) or not value.strip()
                       or ('enum' in fields[k] and value not in fields[k]['enum'])
                       for k, value in args.items())):
            return error(request_id, -32602, 'Invalid tool arguments')
        try:
            return respond(request_id, handler(args))
        except Exception as failure:  # noqa: BLE001 — the protocol requires a response, not a crash
            return error(request_id, -32603, f'{type(failure).__name__}: {failure}')
    if method == 'resources/list':
        return respond(request_id, {'resources': _resources()})
    if method == 'resources/read':
        try:
            return respond(request_id, read_resource(str(params.get('uri', ''))))
        except ValueError as failure:
            return error(request_id, -32602, str(failure))
    if method in ('prompts/list', 'completion/complete'):
        return respond(request_id, {'prompts': []} if method == 'prompts/list' else {'completion': {}})
    if request_id is None:
        return None
    return error(request_id, -32601, f'unsupported method: {method}')


def main() -> int:
    # The MCP protocol is UTF-8; on Windows the console uses the local code page and would break on accented characters.
    for stream in (sys.stdin, sys.stdout):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except json.JSONDecodeError:
            print(json.dumps(error(None, -32700, 'Invalid JSON')), flush=True)
            continue
        response = handle(request)
        if response is not None:
            print(json.dumps(response, ensure_ascii=False), flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
