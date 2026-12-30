#!/usr/bin/env python3
"""Generate the static site in docs/ and the single-file guide.

Usage:
    python tools/build.py            # generate
    python tools/build.py --check    # check that docs/ is up to date (used by the tests)

The site is deterministic: running it twice in a row gives the same result. That is what lets the
freshness test compare what is in docs/ with what the generator produces.
"""

from __future__ import annotations

import argparse
import html
import json
import posixpath
import re
import shutil
import sys
from pathlib import Path

from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / 'docs'
GITHUB = 'https://github.com/TomasVSantos/genealogia-pt'
BASE_URL = 'https://tomasvsantos.github.io/genealogia-pt/'
GITHUB_BLOB = GITHUB + '/blob/main/'

# Method pages, in order, with the short title used in listings.
MODULES = [
    ('00-como-usar', 'Como usar isto com um assistente'),
    ('01-entrevista', 'Entrevista'),
    ('02-territorio', 'Território'),
    ('03-nomes', 'Nomes'),
    ('04-paleografia', 'Paleografia'),
    ('05-prova', 'Prova'),
    ('06-diario', 'Diário'),
    ('07-arvore', 'Árvore e GEDCOM'),
    ('08-privacidade', 'Privacidade'),
    ('09-bloqueios', 'Bloqueios'),
    ('10-emigrantes', 'Emigrantes'),
    ('11-ilhas', 'Ilhas'),
    ('12-roteiro', 'O primeiro passo, hoje'),
]

CASES = [
    ('oleiros', 'Qual dos três Joões era de Vale dos Pinheiros?', 'Portugal rural'),
    ('lisboa', 'Em que dia morreu Fernando Pessoa?', 'Portugal urbano'),
    ('moncao', 'Qual dos dois Manueis de Monção?', 'Identidade ambígua'),
    ('sinal', 'Maria da Conceição já estava batizada?', 'Documento contraditório'),
    ('ilhas', 'A ilha toda numa lista de 67 nomes', 'Madeira e Açores'),
    ('emigrantes', 'O passaporte que só diz o destino', 'Emigrantes'),
]

# Keys are the level values stored in fontes/*.json; the first item of each pair is the
# Portuguese label shown on the site, the second is the tooltip.
LEVELS = {
    'image': ('imagem', 'Abriu-se a página digitalizada e leu-se o texto.'),
    'record': ('registo', 'Leu-se uma transcrição ou ficha de índice.'),
    'catalog': ('catálogo', 'Leu-se apenas a descrição arquivística.'),
    'information': ('informação', 'Leu-se uma página informativa.'),
    'blocked': ('bloqueado', 'Tentou-se e não foi possível. Fica registado.'),
}

LEVEL_CLASS = {
    'image': 'image',
    'record': 'record',
    'catalog': 'catalog',
    'information': 'information',
    'blocked': 'blocked',
}

# Category values stored in fontes/*.json, with the Portuguese label shown on the site.
CATEGORY_LABELS = {
    'Catalogs': 'Catálogos',
    'Indexes': 'Índices',
    'Archives': 'Arquivos',
    'Parish': 'Paroquiais',
    'Civil': 'Civil',
    'Press': 'Imprensa',
    'Emigration': 'Emigração',
    'Services': 'Serviços',
    'Blocked': 'Bloqueio',
    'Territory': 'Território',
    'Military': 'Militares',
    'Notarial': 'Notariais',
    'Community': 'Comunidade',
}


# --------------------------------------------------------------------------- markdown

def md_renderer() -> MarkdownIt:
    md = MarkdownIt('commonmark')
    md.enable(['table', 'strikethrough'])
    return md


def title_of(text: str, fallback: str) -> str:
    for line in text.splitlines():
        if line.startswith('# '):
            return line[2:].strip()
    return fallback


def rewrite_links(html_text: str, source_rel: str) -> str:
    """Convert .md to .html, README.md to index.html and keep the rest."""
    def replace_link(m: re.Match[str]) -> str:
        href = m.group(1)
        if href.startswith(('http://', 'https://', 'mailto:', '#')):
            return m.group(0)
        path, _, anchor = href.partition('#')
        if not path:
            return m.group(0)
        if path.endswith('.md'):
            base, _, file = path.rpartition('/')
            if file == 'README.md':
                file = 'index.html'
            else:
                file = file[:-3] + '.html'
            path = f"{base}/{file}" if base else file
        elif path.endswith('/'):
            path = path + 'index.html'
        new = path + ('#' + anchor if anchor else '')
        return 'href="' + new + '"'
    return re.sub(r'href="([^"]+)"', replace_link, html_text)


def render(text: str, source_rel: str) -> str:
    body = md_renderer().render(text)
    return rewrite_links(body, source_rel)


# --------------------------------------------------------------------------- pages

def page(shell: str, *, title: str, description: str, body: str, depth: int,
           lang: str = 'pt-PT', locale: str = 'pt_PT') -> str:
    root = '../' * depth
    return (shell
            .replace('{{title}}', html.escape(title))
            .replace('{{description}}', html.escape(description))
            .replace('{{body}}', body)
            .replace('{{root}}', root)
            .replace('{{lang}}', lang)
            .replace('{{locale}}', locale)
            .replace('{{github}}', GITHUB)
            .replace('{{base}}', BASE_URL))


def index_row(file: str, number: str, title: str, text: str) -> str:
    """An index entry: number, title, dotted rule, description."""
    return (f'<li><a href="{html.escape(file)}">'
            f'<span class="index__num">{html.escape(number)}</span>'
            f'<span class="index__title">{html.escape(title)}</span>'
            f'<span class="index__guide" aria-hidden="true"></span>'
            f'<span class="index__desc">{html.escape(text)}</span></a></li>')


def case_card(file: str, title: str, label: str) -> str:
    """A case entry: the question on top, the label below."""
    return (f'<a class="case" href="{html.escape(file)}">'
            f'<h3>{html.escape(title)}</h3>'
            f'<p class="label">{html.escape(label)}</p></a>')


# --------------------------------------------------------------------------- guide

def absolutize_links(text: str, source_rel: str) -> str:
    """In a single-file guide, relative links are made to point to the repository."""
    def replace_link(m: re.Match[str]) -> str:
        target = m.group(1)
        if target.startswith(('http://', 'https://', 'mailto:', '#')):
            return m.group(0)
        path, _, anchor = target.partition('#')
        base = posixpath.dirname(source_rel)
        resolved = posixpath.normpath(posixpath.join(base, path))
        if resolved.startswith('..'):
            return m.group(0)
        if path.endswith('/'):
            url = GITHUB + '/tree/main/' + resolved.rstrip('/')
        else:
            url = GITHUB_BLOB + resolved
        if anchor:
            url = url + '#' + anchor
        return '](' + url + ')'
    return re.sub(r']\(([^)]+)\)', replace_link, text)


def guide_markdown() -> str:
    """Concatenate the essentials into a single file, with absolute links."""
    parts: list[str] = []
    header = [
        '# Genealogia PT — guia completo',
        '',
        'Versão portátil de ficheiro único. Pode ser lida num editor de texto, impressa, ou colada numa',
        'conversa com o ChatGPT ou o Claude (em partes, porque é longa).',
        '',
        f'Repositório: {GITHUB}',
        '',
        'As ligações relativas deste guia apontam para o repositório. A versão portuguesa é a fonte de',
        'verdade.',
        '',
        '---',
        '',
    ]
    parts.append('\n'.join(header))

    order = [
        ('metodo/README.md', 'Parte I — O método'),
        ('metodo/00-como-usar.md', ''),
        ('metodo/01-entrevista.md', ''),
        ('metodo/02-territorio.md', ''),
        ('metodo/03-nomes.md', ''),
        ('metodo/04-paleografia.md', ''),
        ('metodo/05-prova.md', ''),
        ('metodo/06-diario.md', ''),
        ('metodo/07-arvore.md', ''),
        ('metodo/08-privacidade.md', ''),
        ('metodo/09-bloqueios.md', ''),
        ('metodo/10-emigrantes.md', ''),
        ('metodo/11-ilhas.md', ''),
        ('metodo/12-roteiro.md', ''),
        ('PROTOCOLO.md', 'Parte II — Protocolo'),
        ('casos/README.md', 'Parte III — Casos'),
        ('casos/oleiros.md', ''),
        ('casos/lisboa.md', ''),
        ('casos/moncao.md', ''),
        ('casos/sinal.md', ''),
        ('casos/ilhas.md', ''),
        ('casos/emigrantes.md', ''),
        ('exemplos/transcricao.md', 'Parte IV — Exemplos'),
        ('exemplos/ler-um-assento.md', ''),
        ('exemplos/diario.md', ''),
        ('exemplos/citacao.md', ''),
    ]

    for path, title in order:
        file = ROOT / path
        if not file.exists():
            continue
        if title:
            parts.append(f'\n# {title}\n')
        text = file.read_text(encoding='utf-8')
        text = text.lstrip('\ufeff')
        text = absolutize_links(text, path)
        # The first heading is already in the part header; it is kept for reference.
        parts.append(text.rstrip() + '\n')
        parts.append('\n---\n')

    parts.append('\n# Parte V — Fontes verificadas\n')
    parts.append(sources_directory_markdown())

    parts.append('\n---\n\nEste guia foi gerado por `tools/build.py` a partir dos ficheiros do '
                  'repositório. Se encontrar um erro, a correcção faz-se no ficheiro original.\n')
    return '\n'.join(parts)


def sources_directory_markdown() -> str:
    lines = [
        'Nível de leitura: `imagem` (leu-se a digitalização), `registo` (índice ou transcrição),',
        '`catálogo` (descrição arquivística), `informação` (página informativa), `bloqueado`',
        '(tentou-se e não foi possível).',
        '',
        '| id | Fonte | Região | Nível | Verificada |',
        '| --- | --- | --- | --- | --- |',
    ]
    for file in sorted((ROOT / 'fontes').glob('*.json')):
        for entry in json.loads(file.read_text(encoding='utf-8')):
            lines.append('| `{id}` | [{name}]({url}) | {region} | `{level}` | {checked} |'.format(
                id=entry['id'],
                name=entry['name'].replace('|', '/'),
                url=entry['url'],
                region=entry['region'],
                level=LEVELS.get(entry['level'], (entry['level'],))[0],
                checked=entry['checked'],
            ))
    return '\n'.join(lines) + '\n'


# --------------------------------------------------------------------------- home

def start_block() -> str:
    """The block that gets sent, read from the README.

    The site and the README say the same thing because it is the same text. A block copied by hand into
    the generator drifted at the first change, and the reader was left with two versions of different
    reliability.
    """
    text = (ROOT / 'README.md').read_text(encoding='utf-8')
    pattern = r'```\n([^\n`]+\nhttps://github\.com/TomasVSantos/genealogia-pt\n.*?)```'
    found = re.search(pattern, text, re.S)
    if not found:
        raise ValueError('README.md no longer has the fenced getting-started block')
    return found.group(1).rstrip('\n')


def thousands(characters: int) -> str:
    return f'{characters // 1000:.0f} mil'


def home(shell: str, sources: list[dict]) -> str:
    the_block = start_block()
    total_mod = len(MODULES)
    read_count = sum(1 for f in sources if f['level'] == 'image')
    blocked = sum(1 for f in sources if f['level'] == 'blocked')
    index = ''.join(index_row(f'metodo/{slug}.html', slug.split('-')[0], title, description)
                     for slug, title, description in CARD_MAP)
    cases = ''.join(case_card(f'casos/{slug}.html', title, label)
                    for slug, title, label in CASES)
    body = f'''
<section class="wrap hero">
  <div class="hero__text">
    <p class="eyebrow">Genealogia portuguesa · com ChatGPT ou Claude</p>
    <h1>Descubra a sua ascendência sem inventar um único nome.</h1>
    <p class="lead">Um método de investigação escrito para ser usado numa conversa normal com o
    ChatGPT ou o Claude. Conta gratuita, telemóvel serve. Sem chaves de API, sem terminal, sem
    custos.</p>
    <div class="actions">
      <a class="btn" href="comecar/index.html">Começar em três minutos</a>
      <a class="btn-text" href="#bloco">ou copiar o bloco</a>
    </div>
    <p class="motto">Nenhum nome entra na árvore sem rasto.</p>
  </div>
  <aside class="imprint" aria-label="O que está aqui dentro">
    <p class="label">O que está aqui dentro</p>
    <dl>
      <div><dt>módulos de método</dt><dd>{total_mod}</dd></div>
      <div><dt>fontes com data</dt><dd>{len(sources)}</dd></div>
      <div><dt>casos reais</dt><dd>{len(CASES)}</dd></div>
    </dl>
  </aside>
</section>

<section class="wrap section" aria-labelledby="problema">
  <h2 id="problema">O problema que isto resolve</h2>
  <div class="dual">
    <div>
      <h3>Os guias antigos</h3>
      <p>Partem do princípio de que o leitor sabe o que é um fundo documental, tem cartão de
      investigador e paciência para visualizadores dos anos 2000.</p>
    </div>
    <div>
      <h3>Os guias de IA</h3>
      <p>Partem do princípio de que a IA sabe onde estão os documentos. Não sabe. E quando não sabe,
      inventa uma cota com muita segurança.</p>
    </div>
  </div>
  <p class="closing">O resultado é sempre o mesmo: uma árvore com trinta nomes, nenhuma citação, e três
  pessoas que nunca existiram. Este projeto faz o contrário — ensina o assistente a conduzir a
  investigação e a parar quando não sabe.</p>
</section>

<section class="wrap section" aria-labelledby="tres">
  <h2 id="tres">Em três minutos</h2>
  <ol class="steps">
    <li><h3>Abra uma conversa</h3>
      <p>No ChatGPT ou no Claude. Uma conversa por ramo: juntos, os avós paternos e os maternos
      começam a trocar pessoas.</p></li>
    <li><h3>Mande isto</h3>
      <p>O endereço do repositório e o que abrir lá dentro. Proíbe invenções e pede uma pergunta de
      cada vez.</p></li>
    <li><h3>Responda a uma pergunta</h3>
      <p>Só a uma. Lugares e pessoas primeiro; as datas vêm depois, e vêm mal.</p></li>
  </ol>
  <div class="promptbox" id="bloco">
    <button class="copy" data-copy="#o-bloco">Copiar</button>
    <pre id="o-bloco">{html.escape(the_block, quote=False)}</pre>
  </div>
  <div class="actions">
    <a class="btn btn--seal" href="PROTOCOLO.html">Ver o protocolo que ele segue</a>
    <a class="btn-text" href="guia/genealogia-pt-guia.md">ou descarregar o guia em Markdown</a>
  </div>
  <p class="more">Sabe a paróquia e um ano aproximado, mas não lê a letra antiga?
  <a href="exemplos/ler-um-assento.html">Veja como chegar a uma transcrição conferida</a>.</p>
</section>

<section class="wrap section" aria-labelledby="metodo">
  <h2 id="metodo">O método, módulo a módulo</h2>
  <p class="sub">Treze módulos, na ordem em que se usam — do que perguntar em casa ao ficheiro que
  não se perde.</p>
  <ol class="index">
    {index}
  </ol>
  <p class="more"><a href="metodo/index.html">Índice dos módulos, com um exemplo em cada</a></p>
</section>

<section class="wrap section" aria-labelledby="cases">
  <h2 id="cases">Seis investigações reais</h2>
  <p class="sub">Não são exemplos ilustrativos: são o trabalho de campo que gerou o método, com as
  falhas incluídas e as datas de consulta.</p>
  <div class="cases">
    {cases}
  </div>
</section>

<section class="wrap section" aria-labelledby="fontes">
  <h2 id="fontes">Fontes verificadas, com nível de leitura</h2>
  <p class="sub">São {len(sources)} fontes registadas, e cada uma diz o que cobre, como se pesquisa, o
  que impede o acesso, e <strong>o que se conseguiu ler</strong> — com data. Uma fonte bloqueada fica
  no diretório: um código 200 não prova acesso.</p>
  <dl class="numbers">
    <div><dt>fontes registadas</dt><dd>{len(sources)}</dd></div>
    <div><dt>lidas na imagem</dt><dd>{read_count}</dd></div>
    <div><dt>bloqueadas, com data</dt><dd>{blocked}</dd></div>
  </dl>
  <div class="actions"><a class="btn btn--ghost" href="fontes/index.html">Explorar as fontes</a></div>
</section>

<section class="wrap section" aria-labelledby="honesto">
  <h2 id="honesto">O que este projeto não faz</h2>
  <dl class="refusal">
    <div><dt>Não promete registos</dt>
      <dd>«Não encontrei» é o que se escreve. «Não existe» exige provas que raramente existem.</dd></div>
    <div><dt>Não confia no nome</dt>
      <dd>Duas pessoas com o mesmo nome são duas pessoas até haver duas coincidências independentes,
      uma delas não sendo o nome.</dd></div>
    <div><dt>Não substitui o arquivo</dt>
      <dd>Um email bem escrito resolve o que nenhum sítio resolve. Há modelo para copiar.</dd></div>
    <div><dt>Não redistribui imagens</dt>
      <dd>Cita e liga. As condições de reprodução variam, e algumas exigem autorização.</dd></div>
  </dl>
</section>
'''
    return page(shell, title='Caderneta · genealogia portuguesa sem inventar nomes',
                  description='Método de investigação para descobrir a ascendência portuguesa com '
                            'ChatGPT ou Claude. Fontes verificadas, casos reais, GEDCOM, privacidade.',
                  body=body, depth=0)


CARD_MAP = [
    ('00-como-usar', 'Como usar', 'O que mandar, e como não perder o fio entre sessões.'),
    ('01-entrevista', 'Entrevista', 'O que perguntar em casa antes de tocar num arquivo.'),
    ('02-territorio', 'Território', 'De «Vale dos Pinheiros» até ao livro certo.'),
    ('03-nomes', 'Nomes', 'Porque o mesmo avô aparece com quatro apelidos.'),
    ('04-paleografia', 'Paleografia', 'Como ler a letra e o que não inventar.'),
    ('05-prova', 'Prova', 'Quando dois documentos discordam.'),
    ('06-diario', 'Diário', 'Onde escrever o que falhou.'),
    ('07-arvore', 'Árvore e GEDCOM', 'Transformar isto num ficheiro que não se perde.'),
    ('08-privacidade', 'Privacidade', 'O que não se publica, e porquê.'),
    ('09-bloqueios', 'Bloqueios', 'Porque o documento existe e o sítio não abre.'),
    ('10-emigrantes', 'Emigrantes', 'Atravessar a fronteira quando o nome muda de forma.'),
    ('11-ilhas', 'Ilhas', 'Madeira e Açores: índices por nome, menos arquivos.'),
    ('12-roteiro', 'Roteiro', 'Dez passos, uma hora, um nome documentado.'),
]


# --------------------------------------------------------------------------- sources

def sources_page(shell: str, sources: list[dict]) -> str:
    blocks = []
    level_order = {'image': 0, 'record': 1, 'catalog': 2, 'information': 3, 'blocked': 4}
    for entry in sorted(sources, key=lambda e: (level_order.get(e['level'], 9), e['name'].lower())):
        level = entry['level']
        links = ''.join(
            f'<li><a href="{html.escape(u)}" rel="noopener">{html.escape(u)}</a></li>'
            for u in entry.get('links', [])
        )
        blocks.append(f'''
<article class="source" data-level="{level}" data-region="{html.escape(entry['region'])}">
  <h3>{html.escape(entry['name'])}</h3>
  <p class="meta"><span class="badge badge--{LEVEL_CLASS[level]}">{LEVELS[level][0]}</span>
  · {html.escape(entry['region'])} · {html.escape(CATEGORY_LABELS[entry['category']])}
  · verificada em {entry['checked']} · <code>{entry['id']}</code></p>
  <dl>
    <dt>Cobertura</dt><dd>{html.escape(entry['coverage'])}</dd>
    <dt>Como pesquisar</dt><dd>{html.escape(entry['search'])}</dd>
    <dt>Acesso</dt><dd>{html.escape(entry['access'])}</dd>
    <dt>API</dt><dd>{html.escape(entry['api'])}</dd>
    <dt>Se falhar</dt><dd>{html.escape(entry['fallback'])}</dd>
    <dt>O que se verificou</dt><dd>{html.escape(entry['evidence'])}</dd>
  </dl>
  <p class="small"><a href="{html.escape(entry['url'])}" rel="noopener">{html.escape(entry['url'])}</a></p>
  {f'<ul class="small">{links}</ul>' if links else ''}
</article>''')

    counts = {n: sum(1 for f in sources if f['level'] == n) for n in LEVELS}
    buttons = [f'<button data-filter="all" aria-pressed="true">Todas ({len(sources)})</button>']
    for level, (_, description) in LEVELS.items():
        buttons.append(f'<button data-filter="{level}" aria-pressed="false" '
                      f'title="{html.escape(description)}">{LEVELS[level][0]} ({counts[level]})</button>')

    body = f'''
<section class="wrap doc doc--wide">
  <p class="breadcrumb"><a href="../index.html">Início</a> › Fontes</p>
  <h1>Fontes</h1>
  <p>{len(sources)} entradas verificadas. Nenhuma é apenas uma ligação: cada uma diz o que cobre, como se
  pesquisa, o que impede o acesso, o que fazer quando falha, e o que se conseguiu ler na data da
  verificação.</p>

  <div class="notice"><strong>Um código 200 não prova acesso.</strong> Em Dezembro de 2026, várias
  fichas do DigitArq devolveram apenas «A atualizar dados». Isso está registado como
  <code>bloqueado</code>, com data, em vez de ser escondido.</div>

  <div class="source-query">
    <label>Pesquisar por nome, lugar ou cota
      <input id="source-query" type="search" placeholder="Ex. Viseu, São João, PT/ADVIS" autocomplete="off">
    </label>
    <label>Região <select id="source-region"><option value="">Todas as regiões</option></select></label>
    <button type="button" id="source-clear">Limpar filtros</button>
  </div>
  <div class="filters" role="group" aria-label="Filtrar fontes por nível de leitura">
    {''.join(buttons)}
  </div>
  <p class="small" role="status">A mostrar <span id="source-count">{len(sources)}</span> fontes.</p>

  {''.join(blocks)}

  <h2>Como acrescentar uma fonte</h2>
  <p>Escolha o ficheiro em <code>fontes/</code>, preencha todos os campos do esquema
  <code>fontes/../schemas/fonte.schema.json</code>, verifique de facto, e descreva em
  <code>evidence</code> o que viu, com nomes e datas. Se não conseguiu entrar, use
  <code>level: "blocked"</code> e o erro exacto. Corra os testes antes de propor a alteração.</p>
</section>
'''
    return page(shell, title='Fontes verificadas · Caderneta',
                  description=f'{len(sources)} fontes portuguesas verificadas com nível de leitura: Torre do Tombo, '
                            'DigitArq, GeneaPT, Tombo.pt, arquivos distritais, ilhas, emigração.',
                  body=body, depth=1)


# --------------------------------------------------------------------------- other pages

def start_page(shell: str, characters: int) -> str:
    body = f'''
<section class="wrap doc narrow">
  <p class="breadcrumb"><a href="../index.html">Início</a> › Começar</p>
  <h1>Começar em três minutos</h1>
  <p>Sem chaves de API, sem terminal, sem instalar nada. Uma conta gratuita do ChatGPT ou do Claude
  chega, e o telemóvel também.</p>

  <h2>1. Abra uma conversa nova</h2>
  <p>Uma por linha de família. Se estiver a fazer os avós paternos e os maternos, use duas conversas:
  as conversas longas começam a confundir pessoas com o mesmo nome.</p>

  <h2>2. Mande isto, tal e qual</h2>
  <p>É a única coisa que há para mandar. Começa pelo endereço; o resto diz ao assistente o
  que abrir lá dentro — as regras, o protocolo, o índice dos treze módulos e a competência para
  agentes.</p>
  <div class="promptbox">
    <button class="copy" data-copy="#bloco-arranque">Copiar</button>
    <pre id="bloco-arranque">{html.escape(start_block(), quote=False)}</pre>
  </div>

  <h2>3. Responda a uma pergunta</h2>
  <p>Só a uma. Comece pelo lugar e pelas pessoas: «a minha avó era de Oleiros, a mãe dela chamava-se
  Ana de Jesus». As datas vêm depois, e vêm mal — quase ninguém se lembra do ano, e quem se lembra
  costuma errar dois ou três.</p>

  <h2>Se ele resumir o repositório em vez de perguntar</h2>
  <p>Escreva «não resumas: faz a primeira pergunta». Um assistente que abre o repositório e depois
  resume não seguiu o protocolo, e o protocolo é a parte que interessa. Para saber se leu mesmo,
  pergunte o que ele faz quando não consegue abrir uma ligação: a resposta certa é pedir-lhe o texto,
  não descrever o que não viu.</p>

  <h2>Se a conta não abrir ligações</h2>
  <p>As aplicações de telemóvel e algumas contas gratuitas não abrem endereços. Nesse caso o
  assistente di-lo-á na primeira linha, e resta o <a href="../guia/index.html">guia num ficheiro
  só</a>: descarregue o Markdown, que tem cerca de {thousands(characters)} caracteres, e cole-o por
  partes, dizendo sempre o que está a colar.</p>
  <blockquote><p>Vou colar-te a parte I do método, em três mensagens. Lê-as e responde apenas
  «lido» entre elas.</p></blockquote>

  <h2>Se não houver espaço nem para isso</h2>
  <p>Fica a linha que resolve metade do problema:</p>
  <blockquote><p>Não tens acesso aos arquivos portugueses. Quando precisares de um documento que não
  consegues abrir, pede-me para eu copiar o texto, e nunca inventes uma cota, um livro ou uma data.
  Faz-me uma pergunta de cada vez.</p></blockquote>

  <h2>Depois disso</h2>
  <p>Se já sabe a paróquia e um ano aproximado, mas não consegue ler a letra antiga, siga
  <a href="../exemplos/ler-um-assento.html">o percurso até uma transcrição conferida</a>, feito com o
  caso de Oleiros.</p>
  <p>Siga o <a href="../metodo/12-roteiro.html">roteiro da primeira hora</a>: dez passos, uma hora, e
  no fim tem um nome documentado e um próximo passo escrito. Se quiser o método completo antes de
  começar, o <a href="../metodo/index.html">método</a> tem treze módulos, e o
  <a href="../PROTOCOLO.html">protocolo</a> é o que o assistente segue.</p>
</section>
'''
    return page(shell, title='Começar · Caderneta',
                  description='Comece a investigar a sua família portuguesa em três minutos: mande o '
                            'endereço do repositório e o bloco que o acompanha.',
                  body=body, depth=1)


def guide_page(shell: str, characters: int, source_count: int) -> str:
    body = f'''
<section class="wrap doc narrow">
  <p class="breadcrumb"><a href="../index.html">Início</a> › Guia</p>
  <h1>Guia completo, num ficheiro</h1>
  <p>Todo o método, o protocolo, os casos, os exemplos e o diretório de fontes num único ficheiro
  Markdown. Serve para ler sem rede, imprimir, guardar, ou colar numa conversa em partes.</p>

  <div class="actions">
    <a class="btn" href="genealogia-pt-guia.md" download>Descarregar o Markdown</a>
    <a class="btn btn--ghost" href="genealogia-pt-guia.html">Ler no navegador</a>
  </div>

  <h2>Para que serve</h2>
  <ul>
    <li><strong>Sem rede.</strong> Markdown abre em qualquer editor de texto, inclusive no telemóvel.</li>
    <li><strong>Sem depender de um modelo.</strong> O texto é o mesmo, seja qual for o assistente.</li>
    <li><strong>Como contexto.</strong> Pode colar secções no início de uma conversa, quando o
      assistente precisa de saber o método.</li>
  </ul>

  <h2>Como colar numa conversa</h2>
  <p>O ficheiro tem cerca de {thousands(characters)} caracteres. Cole por partes, nesta ordem, dizendo sempre o que
  está a colar:</p>
  <ol>
    <li>«Vou colar-te a parte I do método. Lê-a e confirma em duas linhas.»</li>
    <li>«Agora a parte II, o protocolo. Segue-o a partir daqui.»</li>
    <li>«Agora a parte V, as fontes. Usa só estas quando citares arquivos.»</li>
  </ol>

  <div class="notice"><strong>Um aviso honesto.</strong> Colar um guia não torna um assistente capaz de
  abrir arquivos que exigem JavaScript ou sessão. O que o guia faz é impedi-lo de inventar quando não
  consegue abrir. Essa é a parte que interessa.</div>

  <h2>O que está lá dentro</h2>
  <ul>
    <li>Parte I — O método, treze módulos.</li>
    <li>Parte II — O protocolo, e o bloco que se manda ao assistente.</li>
    <li>Parte III — Os seis casos.</li>
    <li>Parte IV — Exemplos: transcrição, diário, citação.</li>
    <li>Parte V — Tabela das {source_count} fontes verificadas, com nível e data.</li>
  </ul>
</section>
'''
    return page(shell, title='Guia completo · Caderneta',
                  description='Descarregue todo o método, protocolo, casos e fontes num único '
                            'ficheiro Markdown autónomo.',
                  body=body, depth=1)


def about_page(shell: str, sources: list[dict]) -> str:
    body = f'''
<section class="wrap doc narrow">
  <p class="breadcrumb"><a href="../index.html">Início</a> › Sobre</p>
  <h1>Sobre, crédito e licença</h1>

  <h2>O que é isto</h2>
  <p>Um método de investigação genealógica portuguesa, escrito para ser usado dentro de uma conversa
  com o ChatGPT ou o Claude. O produto não é o código: é o método verificado — o que procurar, em que
  ordem, e como não concluir o que os documentos não sustentam.</p>

  <h2>Crédito</h2>
  <p>Inspirado no <a href="https://github.com/jotage0410/genealogia-brasil">Genealogia Brasil</a>, de
  <strong>jotage0410</strong>, publicado sob licença MIT. A estrutura de trabalho — entrevistar uma
  pessoa de cada vez, separar prova de hipótese, registar o que falhou — vem de lá, e o crédito é
  dele. O texto português é escrito de novo e trata fontes portuguesas.</p>

  <h2>Licença</h2>
  <p>Código e texto sob licença MIT. Ver o ficheiro <code>LICENSE</code> no repositório. As imagens de
  arquivo citadas pertencem aos respectivos detentores e <strong>não</strong> são redistribuídas: são
  citadas e ligadas, porque as condições de reprodução variam e algumas exigem autorização.</p>

  <h2>Estado</h2>
  <p>O que está verificado tem data. O que não está, está dito. Em {max((s["checked"] for s in sources), default="—")},
  o diretório tem {len(sources)} entradas, e falta verificar os arquivos diocesanos, os destinos de
  emigração, os fundos notariais e a imprensa local — a lista de pistas está em
  <code>fontes/a-verificar.md</code>.</p>

  <h2>Como contribuir</h2>
  <p>Fontes verificadas, casos novos, traduções e revisão de paleografia são bem-vindos. Se sabe mais
  do que este documento sobre um arquivo, essa é a contribuição mais valiosa que pode dar.</p>

  <h2>Contacto</h2>
  <p>Para pedir a remoção de dados pessoais, use o <a href="{GITHUB}/security/advisories/new">canal privado</a>.
  Reserve as discussões públicas para correcções sem dados pessoais.</p>
</section>
'''
    return page(shell, title='Sobre · Caderneta',
                  description='Crédito, licença e estado do projeto Genealogia PT.',
                  body=body, depth=1)


def english_home_page(shell: str, sources: list[dict]) -> str:
    body = f'''
<section class="wrap hero">
  <div class="hero__text">
    <p class="eyebrow">Portuguese genealogy · with ChatGPT or Claude</p>
    <h1>Trace your Portuguese ancestry without inventing a single name.</h1>
    <p class="lead">A research method written to be used inside an ordinary chat with ChatGPT or
    Claude. Free accounts and phones included. No API keys, no terminal, no recurring cost.</p>
    <div class="actions">
      <a class="btn" href="../index.html#bloco">The block to send</a>
      <a class="btn-text" href="../index.html">Read it in Portuguese</a>
    </div>
    <p class="motto">No name enters the tree without a trail.</p>
  </div>
  <aside class="imprint" aria-label="What is in here">
    <p class="label">What is in here</p>
    <dl>
      <div><dt>method modules</dt><dd>{len(MODULES)}</dd></div>
      <div><dt>sources with a date</dt><dd>{len(sources)}</dd></div>
      <div><dt>real cases</dt><dd>{len(CASES)}</dd></div>
    </dl>
  </aside>
</section>

<section class="wrap section" aria-labelledby="what">
  <h2 id="what">What this is</h2>
  <p class="sub">Most Portuguese genealogy guides assume you have a reader's card and enjoy viewers
  built in 2007. Most AI genealogy guides assume the model knows where the documents are. Neither is
  true. This project teaches the assistant to run the investigation and to stop when it does not
  know.</p>
  <div class="notice"><strong>English editions are working editions.</strong> The Portuguese pages are
  the source of truth. Where the two disagree, the Portuguese wins.</div>
</section>

<section class="wrap section" aria-labelledby="read">
  <h2 id="read">Three modules to start with</h2>
  <ol class="index">
    {index_row('../metodo/en/01-entrevista.html', '01', 'Interview',
                  'What to ask at home before touching an archive.')}
    {index_row('../metodo/en/02-territorio.html', '02', 'Territory',
                  'From a hamlet name to the right book.')}
    {index_row('../metodo/en/05-prova.html', '05', 'Evidence',
                  'When two documents disagree.')}
  </ol>
  <p class="more"><a href="../metodo/en/index.html">All thirteen modules</a></p>
</section>
'''
    return page(shell, title='Caderneta · Portuguese genealogy without invented names',
                  description='A method for tracing Portuguese ancestry with ChatGPT or Claude. '
                            'Verified sources, real cases, GEDCOM, privacy.',
                  body=body, depth=1, lang='en', locale='en_GB')


# --------------------------------------------------------------------------- build

def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8', newline='\n')


def collect_sources() -> list[dict]:
    sources: list[dict] = []
    for file in sorted((ROOT / 'fontes').glob('*.json')):
        sources.extend(json.loads(file.read_text(encoding='utf-8')))
    return sources


PUBLIC_EXAMPLES = ('familia.json', 'familia.ged', 'arvore.html')


def build(destination: Path = DOCS) -> dict:
    shell = (ROOT / 'tools' / 'templates' / 'base.html').read_text(encoding='utf-8')
    sources = collect_sources()
    generated: list[Path] = []

    def emit(rel: str, text: str) -> None:
        path = destination / rel
        # The canonical version of an index page is the folder, with a trailing slash. That is the one
        # that gets shared, and the one a social network card identifies itself by:
        # pointing at index.html gives the same page three addresses.
        absolute = BASE_URL + (rel[:-len('index.html')] if rel.endswith('index.html') else rel)
        write(path, text.replace('{{absolute}}', absolute))
        generated.append(path)

    if destination.exists():
        if destination.resolve() != DOCS.resolve() and any(destination.iterdir()):
            raise ValueError('custom build destination must be empty')
        shutil.rmtree(destination)
    destination.mkdir(parents=True)

    # assets
    for name in ('style.css', 'app.js', 'marca.svg', 'social.png'):
        source_path = ROOT / 'tools' / 'assets' / name
        if not source_path.exists():
            raise FileNotFoundError(f'missing asset tools/assets/{name}')
        (destination / 'assets').mkdir(parents=True, exist_ok=True)
        shutil.copy2(source_path, destination / 'assets' / name)
        generated.append(destination / 'assets' / name)

    # markdown pages, keeping the directory structure
    markdown_sources = [
        'metodo/README.md', 'metodo/en/README.md',
        'PROTOCOLO.md', 'casos/README.md', 'exemplos/README.md',
        'fontes/a-verificar.md', 'CONTRIBUTING.md',
        'metodo/en/00-como-usar.md', 'metodo/en/01-entrevista.md', 'metodo/en/02-territorio.md',
        'metodo/en/03-nomes.md', 'metodo/en/04-paleografia.md', 'metodo/en/05-prova.md',
        'metodo/en/06-diario.md', 'metodo/en/07-arvore.md', 'metodo/en/08-privacidade.md',
        'metodo/en/09-bloqueios.md', 'metodo/en/10-emigrantes.md', 'metodo/en/11-ilhas.md',
        'metodo/en/12-roteiro.md',
    ]
    markdown_sources += [f'metodo/{slug}.md' for slug, _ in MODULES]
    markdown_sources += [f'casos/{slug}.md' for slug, _, _ in CASES]
    markdown_sources += ['exemplos/transcricao.md', 'exemplos/diario.md', 'exemplos/citacao.md',
                  'exemplos/ler-um-assento.md']
    markdown_sources += ['integrations/README.md', 'integrations/mcp/README.md', 'skills/README.md',
                  'skills/genealogia-pt/SKILL.md',
                  'skills/genealogia-pt/referencias/fontes.md',
                  'skills/genealogia-pt/referencias/paleografia.md']

    for rel in dict.fromkeys(markdown_sources):
        file = ROOT / rel
        if not file.exists():
            print(f'warning: missing {rel}', file=sys.stderr)
            continue
        text = file.read_text(encoding='utf-8')
        title = title_of(text, file.stem)
        body = render(text, rel)
        depth = rel.count('/')
        if rel.startswith('metodo/en/'):
            lang, locale = 'en', 'en_GB'
        else:
            lang, locale = 'pt-PT', 'pt_PT'
        output = rel[:-3] + '.html'
        if output.endswith('README.html'):
            output = output.replace('README.html', 'index.html')
        emit(output, page(shell, title=title + ' · Caderneta',
                           description=f'{title} — método de genealogia portuguesa.',
                           body=f'<section class="wrap doc">{body}</section>',
                           depth=depth, lang=lang, locale=locale))

    # custom pages
    guide = guide_markdown()
    emit('index.html', home(shell, sources))
    emit('comecar/index.html', start_page(shell, len(guide)))
    emit('guia/index.html', guide_page(shell, len(guide), len(sources)))
    emit('sobre/index.html', about_page(shell, sources))
    emit('fontes/index.html', sources_page(shell, sources))
    emit('en/index.html', english_home_page(shell, sources))

    # downloadable static files (schemas, data, licence)
    static_files = [
        *[(f, 'schemas/' + f.name) for f in sorted((ROOT / 'schemas').glob('*.json'))],
        *[(f, 'fontes/' + f.name) for f in sorted((ROOT / 'fontes').glob('*.json'))],
        *[(ROOT / 'exemplos' / name, 'exemplos/' + name) for name in PUBLIC_EXAMPLES],
        (ROOT / 'LICENSE', 'LICENSE'),
        (ROOT / 'tools' / 'assets' / 'nojekyll', '.nojekyll'),
    ]
    for source_path, rel in static_files:
        if source_path.is_symlink():
            raise ValueError(f'refusing a symbolic link in published files: {rel}')
        if not source_path.exists():
            raise FileNotFoundError(
                f'missing static file {source_path.relative_to(ROOT)}: the published site would have '
                f'a dead link to {rel}')
        destination_file = destination / rel
        destination_file.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source_path, destination_file)
        generated.append(destination_file)

    emit('404.html', page(
        shell,
        title='Página não encontrada · Caderneta',
        description='Esta página não existe. Volte ao início ou procure nas fontes verificadas.',
        body='<section class="wrap doc narrow"><h1>Esta página não existe</h1>'
              '<p>Pode ter mudado de endereço, ou nunca ter existido. Nada aqui é inventado, '
              'incluindo esta página.</p>'
              '<div class="actions"><a class="btn" href="' + BASE_URL + '">Voltar ao início</a>'
              '<a class="btn btn--ghost" href="' + BASE_URL + 'fontes/">Ver as fontes</a></div>'
              '</section>',
        depth=0))

    # single-file guide
    emit('guia/genealogia-pt-guia.md', guide)
    emit('guia/genealogia-pt-guia.html',
         page(shell, title='Guia completo · Caderneta',
                description='Guia completo de genealogia portuguesa num ficheiro.',
                body='<section class="wrap doc">' + render(guide, 'guia.md') + '</section>',
                depth=1))

    return {'files': len(generated), 'sources': len(sources), 'guide_chars': len(guide)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true',
                        help='fail if docs/ does not match the generated output')
    args = parser.parse_args(argv)

    if not args.check:
        info = build()
        print(f"docs/: {info['files']} files, {info['sources']} sources, "
              f"guide with {info['guide_chars']} characters")
        return 0

    # check mode: generate into a temporary directory and compare
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        build(Path(tmp))
        temporary = Path(tmp)
        problems = []
        for file in sorted(temporary.rglob('*')):
            if file.is_dir():
                continue
            rel = file.relative_to(temporary)
            current = DOCS / rel
            if not current.exists():
                problems.append(f'missing from docs/: {rel}')
            elif current.read_bytes() != file.read_bytes():
                problems.append(f'out of date: {rel}')
        if DOCS.exists():
            for file in DOCS.rglob('*'):
                if file.is_file() and not (temporary / file.relative_to(DOCS)).exists():
                    problems.append(f'extra in docs/: {file.relative_to(DOCS)}')
    if problems:
        for p in problems[:20]:
            print(f'ERROR: {p}', file=sys.stderr)
        print('run `python tools/build.py` to regenerate', file=sys.stderr)
        return 1
    print('docs/ is up to date')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
