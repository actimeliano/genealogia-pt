# Fontes

Sessenta e oito entradas verificadas, organizadas por alcance. Não é uma lista de ligações: cada
entrada diz **o que cobre**, **como se pesquisa**, **o que impede o acesso**, **o que fazer quando
falha**, e **o que se conseguiu ler na data da verificação**.

## Os ficheiros

| Ficheiro | Âmbito | Entradas |
| --- | --- | --- |
| [`nacional.json`](nacional.json) | Instituições e plataformas de âmbito nacional | 14 |
| [`distritos.json`](distritos.json) | Arquivos distritais e agregadores | 19 |
| [`colecoes.json`](colecoes.json) | Fundos e colecções específicas, por tema ou região | 16 |
| [`ilhas.json`](ilhas.json) | Madeira e Açores | 7 |
| [`rotas.json`](rotas.json) | Páginas de índices regionais e catálogo diocesano | 5 |
| [`emigracao.json`](emigracao.json) | Passaportes, reprodução, destinos | 7 |

## Os campos

Todos os ficheiros usam o mesmo esquema, definido em
[`../schemas/fonte.schema.json`](../schemas/fonte.schema.json).

| Campo | O que responde |
| --- | --- |
| `id` | Identificador estável, usado nas citações e no diário. |
| `name` | Nome da instituição ou plataforma. |
| `region` | Distrito, região autónoma, país ou `Portugal`. |
| `category` | `Catalogs`, `Indexes`, `Archives`, `Press`, `Emigration`, `Services`, `Blocked`, `Territory`, `Parish`, `Civil`, `Military`, `Notarial`, `Community`. |
| `url` | Endereço de entrada. |
| `coverage` | Que anos, que fundos, que território. |
| `search` | Como se pesquisa, em concreto. |
| `access` | O que funciona e o que não funciona. |
| `api` | Se existe interface pública. Quase sempre não. |
| `fallback` | O que fazer quando não abre. |
| `checked` | Data da verificação, em `AAAA-MM-DD`. |
| `level` | O que se conseguiu ler: `image`, `record`, `catalog`, `information`, `blocked`. |
| `evidence` | A prova da verificação, em uma ou duas frases. |
| `links` | Ligações adicionais úteis (opcional). |

## O que significa «verificado»

Não significa «o sítio existe». Significa que **se abriu a página, se leu o conteúdo e se registou
o que se conseguiu alcançar**, com data. A escala é a de [`../metodo/README.md`](../metodo/README.md):

- `imagem` — leu-se a página digitalizada.
- `registo` — leu-se uma transcrição ou ficha de índice.
- `catálogo` — leu-se a descrição arquivística.
- `informação` — leu-se informação institucional.
- `bloqueado` — tentou-se e não se conseguiu; fica registado para poupar tempo a outros.

Duas consequências deste rigor:

1. **Muitas entradas são `catálogo` ou `informação`, não `imagem`.** É honesto: uma verificação de
   fontes não é uma investigação completa em cada acervo.
2. **As entradas `bloqueado` ficam no ficheiro.** Uma lista que só mostra o que funciona é uma
   lista que faz perder tardes.

## O que está em falta

- **Arquivos diocesanos e mitras.** Porto, Braga, Coimbra, Évora, Lisboa, Portalegre, Funchal, Angra
  e Ponta Delgada. São estes que guardam as dispensas de impedimento, que são o melhor documento
  de parentesco que existe em Portugal. Falta verificar cada um.
- **Fundos notariais** por distrito. Só um exemplo está descrito.
- **Imprensa local** fora de Lisboa, de Ponte de Lima e de Vila Verde.
- **Destinos de emigração** além do Brasil: Estados Unidos, Havaí, Venezuela, Guiana, Bermudas,
  Canadá, França, Alemanha.
- **Arquivos municipais** que não usam Archeevo nem GISA.
- **Casa Pia, orfanatos e misericórdias** fora de Lisboa.

As pistas já recolhidas, ainda não verificadas, estão em [`a-verificar.md`](a-verificar.md). É uma
lista de trabalho, não uma lista de fontes.

## Como acrescentar uma fonte

1. Escolha o ficheiro certo pelo âmbito. Se for uma colecção temática, `colecoes.json`.
2. Preencha **todos** os campos. Um campo vazio é uma pergunta que fica sem resposta.
3. Verifique de facto: abra a página, procure uma ficha concreta, tente a pesquisa.
4. Escreva em `evidence` o que viu, com nomes e datas. «Parece bom» não é evidência.
5. Se não conseguiu entrar, use `level: "blocked"` e descreva o erro exacto. É uma contribuição
   tão válida como as outras.
6. Corra os testes: `python -m unittest discover -s tests`.

## Uma nota sobre o DigitArq

A rede DGLAB mudou de plataforma e os visualizadores dependem de JavaScript. Em várias verificações,
as fichas devolveram apenas «A atualizar dados» — o catálogo existe, o conteúdo não chega a ser
servido. É por isso que este projecto usa, como plano B sistemático, as páginas preservadas no
[Arquivo.pt](https://arquivo.pt/): as descrições antigas continuam legíveis em texto e frequentemente
trazem cotas, datas e referências que a página actual não mostra.
