# Contribuir

Este projecto vive de uma coisa: **fontes verificadas e casos honestos**. Um ficheiro novo que diga
«este arquivo tem registos paroquiais» sem dizer o que se conseguiu ler não ajuda ninguém.

## O que faz mais falta

Por ordem de utilidade:

1. **Arquivos diocesanos e mitras.** São os que guardam as dispensas de impedimento, o melhor
   documento de parentesco que existe em Portugal. A lista de pistas está em
   [`fontes/a-verificar.md`](fontes/a-verificar.md).
2. **Fundos notariais por distrito.** Escrituras, testamentos, procurações e inventários. A fonte mais
   subaproveitada da genealogia portuguesa.
3. **Casos novos**, sobretudo dos territórios que faltam: Brasil, Havaí, Venezuela, França, Guiana.
4. **Revisão de paleografia.** Se lê manuscrito do século XVIII, há transcrições para confirmar.
5. **Traduções.** As versões inglesas são edições de trabalho; revê-las é útil.
6. **Imprensa local** fora de Lisboa e de Ponte de Lima.

## Antes de escrever

Leia [`metodo/README.md`](metodo/README.md). A escala de níveis — `imagem`, `registo`, `catálogo`,
`informação`, `bloqueado` — é o vocabulário comum. Sem ela, uma contribuição não é comparável com as
outras.

## Acrescentar uma fonte

1. Escolha o ficheiro em [`fontes/`](fontes/) pelo âmbito: nacional, distrital, colecções, ilhas,
   emigração.
2. Preencha **todos** os campos do esquema [`schemas/fonte.schema.json`](schemas/fonte.schema.json):
   `id`, `name`, `region`, `category`, `url`, `coverage`, `search`, `access`, `api`, `fallback`,
   `checked`, `level`, `evidence`.
3. Verifique de facto. Abra o sítio, chegue a uma ficha concreta, tente uma pesquisa. Um código 200
   não é verificação.
4. Escreva em `evidence` o que viu, com nomes e datas: «Li a lista de 67 locais e o aviso de que os
   registos posteriores a 1860 não estão conferidos». Não escreva «parece bom».
5. Se não conseguiu entrar, use `level: "blocked"`, descreva o erro exacto e a data. É uma
   contribuição tão válida como as outras.

## Acrescentar um caso

Um caso precisa de cinco coisas, e falha se faltar uma:

1. **Uma pergunta clara**, na primeira linha.
2. **Uma citação com código de referência** (ou cota, ou identificador persistente).
3. **A distinção entre documentado, provável e hipótese.**
4. **O que falta confirmar**, explicitamente.
5. **A data da consulta.**

Se o caso não deu resultado, publique-o à mesma. Os bloqueios são informação: [`casos/ilhas.md`](casos/ilhas.md)
existe precisamente porque uma pesquisa automatizada não devolveu resultados.

## Escrever

- **Português europeu**, com o Acordo Ortográfico de 1990 na prosa. Dentro de transcrições, guarda-se
  a grafia original.
- **Nada de adjectivos que os documentos não sustentam.** «Ilustre» e «humilde» são juízos; «jornaleira»
  é o que está escrito.
- **Diga «não encontrei».** Não diga «não existe» sem provas.
- **Nomes próprios sempre como no documento**, com a forma moderna entre parênteses quando ajudar.
- **Datas em `AAAA-MM-DD`** nos campos técnicos, e por extenso quando citar o documento.
- **Sem emojis.** Um documento histórico não precisa deles.

## Estrutura do repositório

```
metodo/      o método, em português (fonte de verdade)
metodo/en/   edições inglesas de trabalho
fontes/      fontes verificadas (JSON) e listas de pistas
casos/       investigações reais
exemplos/    GEDCOM, transcrição, diário, citação
schemas/     esquemas JSON
skills/      competência para agentes
integrations/ MCP opcional
tools/       gerador do sítio, GEDCOM, verificação de ligações
tests/       testes
docs/        sítio gerado (não editar à mão)
launch/      materiais de lançamento, não publicados
```

**`docs/` é gerado.** Nunca edite lá nada: a alteração perde-se na próxima construção. Edite a fonte
em `metodo/`, `casos/`, `fontes/` ou `tools/`.

## Ferramentas

Requisitos: Python 3.10 ou superior.

```bash
python -m venv .venv
.venv/Scripts/activate        # Windows
source .venv/bin/activate     # macOS e Linux
pip install -r requirements-dev.txt

python tools/build.py          # gera docs/ e o guia de ficheiro único
python tools/gedcom.py exemplos/familia.json
python -m unittest discover -s tests -v
```

Antes de abrir um pull request:

```bash
python tools/build.py
python -m unittest discover -s tests
```

Os testes verificam os esquemas, a frescura de `docs/`, as ligações internas, o GEDCOM e a paridade
entre o método português e as edições inglesas. Se alterou texto de método, é normal que o teste de
frescura falhe até correr `tools/build.py`.

## Convenções de código

- Python sem dependências para além de `markdown-it-py`, `jsonschema` e, opcional, `Pillow`.
- Sem `print` de depuração em código entregue.
- Funções pequenas, com nomes em inglês.
- Os identificadores de dados seguem o esquema: `P-0001`, `F-0001`, e `id` de fonte em
  `minusculas-com-hifens`.

## Commits

A autoria é de quem revê e assina. `Co-authored-by:` serve para creditar pessoas que escreveram parte da
alteração; o GitHub acrescenta-o ao juntar um pull request. Não se usa para assistentes nem para geradores
de código, e não se acrescentam `Signed-off-by:` nem linhas de ferramenta («Generated by …»).

A mensagem escreve-se em inglês, mesmo quando o assunto é português: o registo é de consulta rápida e
não uma peça do método. A prosa do repositório continua em português europeu.

Num clone novo, active o `commit-msg` versionado em `.githooks/`, que recusa esses rodapés:

```bash
git config core.hooksPath .githooks
```

A CI faz a mesma verificação sobre o histórico, para o caso de o hook ter sido contornado.

## Pull requests

Um PR deve poder ser revisto em cinco minutos. Para isso:

- Um assunto por PR. Não misture uma fonte nova com uma alteração de estilo do sítio.
- Diga no texto o que verificou e como. «Abri a página, li a ficha X, o nível é `catálogo`.»
- Se mudou o método, diga que módulo e porquê.
- Se não conseguiu correr os testes, diga isso em vez de os ignorar.

## O que não aceitamos

- Nomes de pessoas vivas sem consentimento documentado.
- Cópias de imagens de arquivo cuja reprodução exija autorização.
- Árvores copiadas de outros sítios sem verificação: a citação circular é o erro mais comum da
  genealogia publicada.
- Conteúdo gerado por IA apresentado sem revisão humana. A IA ajuda a ler e a organizar; a conclusão é
  de quem assina.

## Conduta

Discorde do argumento, não da pessoa. Um caso mal documentado corrige-se com uma citação melhor, não
com desdém. E se alguém pedir que um familiar vivo desapareça do repositório, o pedido atende-se
primeiro e discute-se depois.

## Licença

Ao contribuir, aceita que o seu contributo seja publicado sob a licença MIT do projecto. Ver
[`LICENSE`](LICENSE).
