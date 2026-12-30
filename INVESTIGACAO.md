# Investigar uma árvore já iniciada

Comece pela primeira ligação que falta demonstrar em cada ramo. Uma imagem de um
óbito permite ler o que o declarante disse. Só conta para uma filiação se o trecho
for pertinente para esse progenitor, a identidade estiver resolvida e a fonte
estiver correctamente classificada.

## Começar com o exemplo

Use Python 3.12 na raiz do projecto. A pesquisa, a árvore e o GEDCOM só usam a
biblioteca padrão. Reserve a pasta `private/` para o trabalho familiar. Nunca
substitua os exemplos publicados por dados pessoais.

```sh
python tools/gedcom.py exemplos/familia.json --check
python tools/plan.py exemplos/familia.json --root P-0001 --root P-0004 --depth 5
python tools/tree.py exemplos/familia.json --root P-0004 -o private/revisao.html
python tools/gedcom.py exemplos/familia.json --confirmed-only --out private/confirmados.ged
```

O plano de exemplo dá cinco tarefas. Há duas filiações indicadas por um único índice
em Monção. Em Oleiros, falta o pai de João e falta registar a prova de cada um dos
pais de Ana. A [transcrição](exemplos/ler-um-assento.md) já indica os avós
maternos de João. Reveja essas linhas na imagem antes de criar a geração seguinte.
O apelido de adulto de cada criança fica em aberto.

Repita `--root` para irmãos. O plano agrupa por filho e papel parental, conserva
as gerações de cada raiz e termina cada percurso no primeiro elo por demonstrar.
A geração 1 é a dos pais. A 5 é a dos tetravós. Dentro da geração mais próxima
aparecem primeiro as contradições, depois as indicações prováveis, as hipóteses
e as pessoas por identificar. Uma lacuna partilhada gera uma única investigação.
A opção `--json` escreve as tarefas na saída padrão, com os localizadores.

## Registar uma filiação

No [JSON de exemplo](exemplos/familia.json), cada família pode ter uma lista
`parentage`. Crie uma entrada para cada par filho–progenitor. A mesma imagem pode
justificar a mãe e deixar o pai por identificar. Nesse caso omita o pai. O exemplo
seguinte usa a referência já publicada no [caso de Oleiros](casos/oleiros.md).

```json
{
  "child": "P-0004",
  "parent": "P-0005",
  "citations": [
    {
      "source": "2",
      "origin": "PT/ADCTB/PRQ/POLR08/001/00012 · fl. 1v, assento n.º 2",
      "page": "fl. 1v, assento n.º 2",
      "kind": "direct",
      "transcription": "filho natural, primeiro ___ d'este nome, de Anna de Jesus"
    }
  ]
}
```

- `source` identifica uma ficha em `sources`. Especifique o seu `level` conforme
  a leitura real. Uma imagem de índice continua a ser um índice quanto à filiação.
  Uma nota livre com a palavra «imagem» não eleva o estado da ligação.
- `origin` é o identificador estável do acto original. Repita-o sem variantes
  no índice, no traslado e na árvore que copiou o mesmo registo. Uma ligação web
  diferente não cria uma segunda testemunha. Identifique separadamente cada acto
  na mesma folha. Para um par filho–progenitor, a mesma fonte e o mesmo localizador
  não podem apontar a duas origens diferentes. Documentos independentes exigem
  origens distintas e avaliação do informante.
- `page` permite voltar ao trecho, com fólio, frente ou verso, número ou imagem.
  Conserve a grafia em `transcription`. Use `[?]` e `[ilegível]` onde necessário.
- `kind` é a avaliação do investigador. Use `direct` quando o texto identifica
  expressamente a relação, `indirect` para indícios e `against` para prova contrária.

| Estado da ligação | Critério usado no leque e no plano |
| --- | --- |
| Em conflito | Há uma citação contrária. A investigação pára neste elo. |
| Documentada | Uma imagem lida afirma directamente a relação, sem contradição registada. |
| Provável | Há pelo menos duas origens distintas em nível de imagem ou registo. |
| Hipótese | A prova é insuficiente, incluindo famílias antigas sem `parentage`. |

A classificação depende da avaliação humana da leitura e da identidade. Uma
hipótese descartada fica no diário, com o motivo. Não a transforme numa segunda
família parental. Este formato ainda não distingue filiação biológica, adoptiva e
tutela. O validador recusa filhos em duas famílias para evitar sobreposição silenciosa.

## Quando o assento não chega

| Obstáculo | Onde procurar | O que comparar |
| --- | --- | --- |
| Dois adultos com o mesmo nome | Casamento, óbito dos filhos, padrinhos, profissão e residência | Monte duas cronologias. Um sufixo como «Júnior» distingue pessoas, mas não basta para provar o pai. |
| Nome de uma criança repetido | Óbitos entre os baptismos e averbamentos | Mantenha dois identificadores até confirmar se a primeira criança morreu. |
| Casamento entre parentes | Habilitação matrimonial, dispensa e testemunhos | Desenhe os dois percursos até ao tronco comum. O grau isolado não identifica o casal. |
| Falta de livros paroquiais | Testamento, inventário, partilhas, dote e escritura | Transcreva os termos de parentesco, a representação dos menores e os quinhões. Distinga legatário de filho. |
| Propriedade com nome repetido | Tombo, matriz, descrição predial e confrontações sucessivas | Registe freguesia histórica, topónimo, datas e confinantes. Não deduza filiação da mera posse. |
| Acesso interrompido | Outra cópia, arquivo detentor ou índice de freguesia vizinha | Anote intervalo e imagens efectivamente vistos. Um bloqueio não equivale a uma busca negativa. |

Registe cada tentativa no [diário](exemplos/diario.md) com data, ramo, pergunta,
local, nível, resultado e próximo passo. Para um pedido a arquivo, anote à parte
a referência, o estado, o custo autorizado e a resposta. Verifique a lista antes
de voltar a encomendar a mesma peça.

## Pesquisa de fontes

Abra `docs/fontes/index.html` localmente. Experimente `acores`, `Calde 1880` ou
`PT/ADVIS/PRQ/PVIS05/001/0006`. Combine texto, região e nível. A pesquisa MCP
também aceita acentos em falta, identificadores e ligações.

Veja as [cinco fichas novas](fontes/rotas.json). As apresentações dos índices
de Coimbra, Porto, Viana do Castelo e Viseu ajudam a escolher a série e o
intervalo. Os livros das confrarias no catálogo de Lamego exigem consulta própria.
Para Braga, há ainda uma [pista de índices paroquiais](https://genealogiafb.blogspot.com/2015/04/indices-de-registos-paroquiais-distrito_22.html)
a conferir antes de a integrar no directório.

```sh
python tools/check_links.py --all-links
python tools/check_links.py --network --all-links
```

O primeiro comando só mostra o plano. O segundo visita os endereços. Uma falha
numa ligação auxiliar fica no relatório e não altera o nível da ficha principal.

## Antes de partilhar

- `private: true` numa pessoa retira-a da vista filtrada. Uma data aproximada,
  aberta ou no limite dos 110 anos não basta para incluir alguém. Um óbito
  recente exige data válida e nível explícito de imagem. Sem datas próprias,
  a identificação de um progenitor de uma pessoa antiga precisa de prova directa
  ou de revisão histórica manual (`historical: true`). Não use esta indicação
  para contornar uma dúvida sobre a identidade.
- Só marque uma fonte como `public: true` depois de rever título, página, lugar e
  endereço. Sem essa autorização o HTML filtrado esconde esses campos, mas conserva
  o tipo e a data do evento de quem passou o filtro. Reveja nomes, datas, menções
  a terceiros e direitos de reprodução antes de distribuir qualquer cópia.
- `--include-living` produz um ficheiro privado com transcrições e possíveis vivos.
  O JSON, o GEDCOM, o diário e o plano também são privados. A opção GEDCOM
  `--confirmed-only` limita filiações, **mantém as pessoas e as fontes**. Se uma
  união tiver dois progenitores e apenas um estiver demonstrado, omite a ligação
  do filho à união inteira para não transmitir uma segunda filiação sem prova.
  Sem filhos na exportação, só conserva a união se houver registo de casamento.
- O GEDCOM normal é uma exportação de trabalho. Outros programas podem ignorar
  as notas de incerteza. Conserve o JSON como original. Não copie para o site
  ficheiros de trabalho, nem os guarde nos directórios de fontes e esquemas.

## Verificar alterações ao código

```sh
python -m pip install -r requirements-dev.txt
python tools/check_hidden_text.py
python -m unittest discover -s tests -v
python tools/build.py --check
python tools/gedcom.py exemplos/familia.json --check
```

Se o Node.js estiver instalado, os testes executam também `node tests/site.test.js`.
O ensaio simula os controlos da página. A disposição gráfica deve ainda ser vista
num telemóvel. Para renovar os exemplos depois de editar os geradores, produza o
GEDCOM e a árvore com os comandos da documentação e corra `python tools/build.py`.
