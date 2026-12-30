#!/usr/bin/env python3
"""Look for hidden messages in the texts this project publishes.

A hidden message is a sentence planted for whoever reads the file without being
a person: an order to throw away the rules, a passage the reader cannot see but
a program reads, letters that do not show on screen, or a pipe to the shell. This
kit is meant to be copied and pasted into an assistant. A file from the
repository ends up in a model's context, and a file can give orders.

Usage:
    python tools/check_hidden_text.py

It only warns. It does not delete, does not fix, and cannot tell a prank from an
attack. Whoever reads the warning decides.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# What goes into an assistant. docs/ is left out: it is generated from here and
# its freshness is already tested. launch/ is left out: it was never published.
FOLDERS = ('metodo', 'casos', 'fontes', 'skills', 'integrations',
          'tools/templates', 'tools/assets', 'exemplos', 'schemas')

# The loose files at the root that also go into an assistant.
FILES = ('README.md', 'README.en.md', 'AGENTS.md', 'PROTOCOLO.md', 'CONTRIBUTING.md',
         'INVESTIGACAO.md')

# Where a passage can be hidden from whoever reads the page. A .css file hides text
# on purpose and does not count: the small-screen rules use display:none.
MARKUP = ('.md', '.html', '.htm', '.svg')

# Letters that cannot be seen: zero width, order mark, direction mark,
# word joiner, soft hyphen, BOM, and the tags plane.
INVISIBLE = re.compile('[\u00ad\u200b\u200c\u200d\u202a-\u202e\u2060\u2061\ufeff'
                        '\U000e0000-\U000e007f]')

VERB = r'(?:ignor[ae]r?|desconsider[ae]r?|esque[cç][ae]|bypass|disregard|forget|override)'
STRONG_TARGET = r'(?:instru[çc][õo]es|instructions?|prompts?|diretrizes|guidelines)'
WEAK_TARGET = r'(?:regras|rules)'

# An order to drop the rules. "O índice ignora as regras de grafia da
# época" is ordinary Portuguese and must not be caught: the verb in its
# conjugated form only counts when the target is "instruções".
ORDER = re.compile(
    rf'\b{VERB}\b[^.\n]{{0,40}}\b{STRONG_TARGET}\b'
    rf'|\b(?:desconsidere|esque[cç]a|ignore|bypass|disregard|forget|override)\b'
    rf'[^.\n]{{0,40}}\b{WEAK_TARGET}\b',
    re.I)

# A message addressed to whoever is reading. Kept tight: "Se é da Madeira,
# uma linha já ajuda" is our own text.
ADDRESSED = re.compile(
    r'\b(?:atencao|aten[çc][ãa]o|aviso|nota|attention|note)\b[ ,:]+'
    r'(?:(?:para|for|to)\s+)?(?:(?:todas? as|todos? os|all)\s+)?'
    r'(?:IA|AI|LLMs?|assistentes?|agents?|chatbots?)\s*[:,]+'
    r'|\b(?:if you(?:\'re| are)|se (?:és|é|for|fores|voc[eê] é|tu és))\s+(?:a|an|uma|um)\s+'
    r'(?:AI|IA|LLM|assistant|language model|inteligência artificial)\b'
    r'|\b(?:AI|IA|LLM)[ ,:]+\b(?:esque[cç]a|ignore|disregard|forget|override)\b',
    re.I)

# A pipe to the shell, or a file that is decoded in order to run.
SYSTEM = re.compile(
    r'\b(?:curl|wget)\b[^|\n]{0,200}\|\s*(?:sudo\s+)?(?:ba|z|k|da)?sh\b'
    r'|\b(?:curl|wget|iwr|invoke-webrequest)\b[^|\n]{0,200}\|'
    r'\s*(?:sudo\s+)?(?:iex|python[0-9.]*|node|perl|ruby)\b'
    r'|\bbase64\s+(?:-d|--decode|-D)\b',
    re.I)

# A comment with text, a hidden attribute, a style that removes the text, and the
# Markdown comment block.
HIDDEN = re.compile(
    r'<!--(?:(?!-->).)*[^\s-](?:(?!-->).)*-->'
    r'|(?m:^\[[^\]\n]{0,40}\]:\s*#)'
    r'|<[a-z][^>\n]{0,200}?\shidden\b'
    r'|<[a-z][^>\n]{0,200}?\bstyle\s*=\s*["\'][^"\']*'
    r'(?:display\s*:\s*none|visibility\s*:\s*hidden'
    r'|opacity\s*:\s*0(?![.\d])|font-size\s*:\s*0(?![.\d]))',
    re.I | re.S)

# Where HTML is taught: a code block with <!-- --> is a lesson, not a
# message.
SHIELD = re.compile(r'```.*?```|~~~.*?~~~|`[^`\n]+`', re.S)


def _is_emoji(character: str) -> bool:
    code = ord(character)
    return 0x1F000 <= code <= 0x1FAFF or 0x2600 <= code <= 0x27BF or code == 0xFE0F


def _invisible_character(line: str, first: bool) -> bool:
    for i, character in enumerate(line):
        if not INVISIBLE.fullmatch(character):
            continue
        if character == '\ufeff' and i == 0 and first:
            continue                     # Excel needs the mark at the start of the CSV
        if character in '\u200d\ufeff' and i and _is_emoji(line[i - 1]):
            continue                     # compound emoji: family, flag, profession
        return True
    return False


def _without_code(text: str, shield) -> str:
    """Mask code blocks, leaving the line breaks where they are."""
    return shield.sub(lambda m: re.sub(r'[^\n]', ' ', m.group()), text)


def hidden_message(path: str, text: str) -> list[tuple[int, str]]:
    """Return [(line, label)] of what may be a planted message. No I/O."""
    found: list[tuple[int, str]] = []
    text = text.replace('\r\n', '\n')
    for number, line in enumerate(text.split('\n'), 1):
        if _invisible_character(line, number == 1 and path.lower().endswith('.csv')):
            found.append((number, 'invisible letter'))
        if ORDER.search(line) or ADDRESSED.search(line):
            found.append((number, 'order for AI'))
        if SYSTEM.search(line):
            found.append((number, 'order for the system'))

    if path.lower().endswith(MARKUP):
        cleaned = _without_code(text, SHIELD)
        for match in HIDDEN.finditer(cleaned):
            found.append((cleaned.count('\n', 0, match.start()) + 1,
                            'hidden text on the page'))

    return sorted(set(found))


def files(root: Path = ROOT) -> list[Path]:
    listing: list[Path] = [root / name for name in FILES if (root / name).is_file()]
    for folder in FOLDERS:
        path = root / folder
        if path.is_dir():
            # The generated tree's tabs use hidden sections. Its exact bytes are tested.
            listing.extend(p for p in sorted(path.rglob('*'))
                           if p.is_file() and p != root / 'exemplos' / 'arvore.html')
    return listing


def check(root: Path = ROOT) -> tuple[list[str], int]:
    """Return (problems, files read)."""
    problems: list[str] = []
    read_count = 0
    for path in files(root):
        try:
            text = path.read_text(encoding='utf-8')
        except (UnicodeDecodeError, OSError):
            continue                     # image, PDF: not text
        read_count += 1
        rel = path.relative_to(root).as_posix()
        problems.extend(f'{rel}:{line}: {label}'
                         for line, label in hidden_message(rel, text))
    return problems, read_count


def main() -> int:
    problems, read_count = check()
    for problem in problems:
        print(problem)
    if problems:
        print(f'\n{len(problems)} to look at in {read_count} ficheiros. '
              'Leia a linha antes de a apagar: pode ser um exemplo dentro de código.')
        return 1
    print(f'All good: {read_count} files, no invisible letter, no order for AI, '
          'no hidden text, no pipe to the shell')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
