# 07 · Árvore e GEDCOM

A árvore é o resultado; o diário é o processo. Não os misture. Uma árvore só deve conter o que
está documentado ou provável — as hipóteses ficam na lista de pistas, à espera.

## O que é uma ficha de pessoa

Um registo mínimo, em texto, que responde a tudo:

```
P-0012
Nome: João (apelido de adulto desconhecido)
Nascimento: 26/11/1899, cerca de — data de nascimento declarada no assento
Batismo: 15/01/1900, Oleiros, Castelo Branco
Mãe: Ana de Jesus (P-0013)
Pai: não nomeado no assento
Estado: documentado (batismo), hipótese (ligação ao óbito de 1981)
Fontes: F-oleiros-1900-02
```

Duas escolhas que poupam anos:

- **O campo «Estado» não é decorativo.** É o que impede que uma hipótese se torne facto por ter
  sido copiada cinco vezes.
- **O nome deve ser o do documento.** O apelido de uso vai para uma nota. Um dia vai precisar de
  encontrar «Anna de Jesus» e não «Ana de Jesus».

## Do diário à árvore

Faça isto em três passos, e não ao contrário:

1. **Reúna os factos documentados** do diário. Cada um tem uma citação.
2. **Ligue-os** só quando a ligação está no documento (filiação, casamento, óbito com filiação).
3. **Deixe de fora** o que não tem ligação documentada. Vai doer. É o que torna a árvore fiável.

## GEDCOM, em cinco minutos

GEDCOM é o formato que praticamente todos os programas de genealogia sabem ler e escrever. A
versão mais compatível é a **5.5.1**, de 1999, e é a que deve usar.

A estrutura é simples: linhas com um número de nível, uma etiqueta, e um valor.

```
0 HEAD
1 CHAR UTF-8
1 GEDC
2 VERS 5.5.1
0 @P1@ INDI
1 NAME João
1 SEX M
1 BIRT
2 DATE 26 NOV 1899
2 PLAC Oleiros, Castelo Branco, Portugal
1 BAPM
2 DATE 15 JAN 1900
2 PLAC Oleiros, Castelo Branco, Portugal
1 FAMC @F1@
0 @P2@ INDI
1 NAME Ana /de Jesus/
1 SEX F
1 FAMS @F1@
0 @F1@ FAM
1 CHIL @P1@
1 WIFE @P2@
0 TRLR
```

O que isto diz: um rapaz chamado João, nascido e batizado em Oleiros, filho de Ana de Jesus. Não há
pai porque o assento não o nomeia — e é assim que deve ser. **Um GEDCOM honesto tem buracos.**

Etiquetas que vai usar:

| Etiqueta | Significa |
| --- | --- |
| `INDI` | Indivíduo |
| `FAM` | Família (casal e filhos) |
| `NAME` | Nome, com o apelido entre barras: `João /Ferreira/` |
| `BIRT` / `BAPM` / `DEAT` / `BURI` | Nascimento, batismo, óbito, sepultura |
| `MARR` / `DIV` | Casamento, divórcio |
| `DATE` / `PLAC` | Data e lugar de um evento |
| `FAMC` / `FAMS` | Família como filho / como cônjuge |
| `SOUR` + `PAGE` | Fonte e local exacto dentro dela |
| `NOTE` | Nota livre |
| `CHAR UTF-8` | Codificação. Sem esta linha, os acentos corrompem. |

## Datas: como não mentir num campo de data

O GEDCOM tem modificadores, e usá-los é a diferença entre uma árvore rigorosa e uma inventada.

| Situação | Escreva | Porquê |
| --- | --- | --- |
| Leu a data no documento | `2 DATE 15 JAN 1900` | Data exacta, documentada. |
| Calculou a partir da idade | `2 DATE ABT 1866` | Aproximada. |
| Só sabe que é antes de | `2 DATE BEF 1911` | Limite superior. |
| Só sabe que é depois de | `2 DATE AFT 1893` | Limite inferior. |
| Intervalo conhecido | `2 DATE BET 1893 AND 1895` | Faixa. |

Nunca escreva uma data exacta que não leu. Um `ABT 1866` é informação; um `12 MAR 1866` inventado
é lixo que se propaga para sempre.

## Lugares: uma convenção só

Escolha uma ordem e nunca a mude. A nossa é do mais pequeno para o maior:

```
Lugar, Freguesia, Concelho, Distrito, Portugal
```

Exemplo: `Vale dos Pinheiros, Oleiros, Oleiros, Castelo Branco, Portugal`. Se o documento só diz
«Oleiros», escreva `Oleiros, Castelo Branco, Portugal` e não invente o lugar.

## Fontes dentro do GEDCOM

Cada facto documentado deve levar a sua fonte, com o local exacto:

```
1 BAPM
2 DATE 15 JAN 1900
2 PLAC Oleiros, Castelo Branco, Portugal
2 SOUR @S1@
3 PAGE fl. 1v, assento n.º 2
0 @S1@ SOUR
1 TITL Livro de registo de baptismos de 1900, Paróquia de Oleiros
1 AUTH Arquivo Distrital de Castelo Branco
1 PUBL PT/ADCTB/PRQ/POLR08/001/00012
1 NOTE Imagem: https://digitarq.arquivos.pt/api/rdigital/dissemination?fileId=39126217 (consultado em 29/12/2026).
```

É mais trabalho. É também a única forma de, dentro de dez anos, alguém poder verificar uma linha da
sua árvore sem lhe telefonar.

## Ver a árvore sem instalar nada

O GEDCOM guarda; não mostra. Para ver o resultado — os ascendentes num leque, cada ficha com a
citação de cada facto e o nível alcançado, uma linha do tempo com as vidas sobrepostas — há um
segundo ficheiro, gerado do mesmo JSON:

```bash
python tools/tree.py exemplos/familia.json -o exemplos/arvore.html
```

Sai um HTML único, com o CSS e o JavaScript lá dentro: abre com dois cliques, sem internet e sem
conta. A linha de cada ligação diz o que se sabe — cheia para documento lido na imagem, tracejada
para provável, pontilhada para hipótese — e o rodapé diz quantas pessoas vivas ficaram de fora. O
exemplo está em [`../exemplos/arvore.html`](../exemplos/arvore.html); abra-o antes de gerar o seu.

## Pedir a um assistente

O prompt que funciona:

> Converte esta lista de pessoas e eventos num GEDCOM 5.5.1 válido. Regras: `0 HEAD` com
> `1 CHAR UTF-8` e `1 GEDC / 2 VERS 5.5.1`, identificadores `@P1@`, `@F1@`, `0 TRLR` no fim.
> Usa `ABT` para datas calculadas e não acrescentes nenhuma data que não esteja na minha lista.
> Onde falta o pai, não cries um pai. No fim, diz-me quantos indivíduos e quantas famílias
> escreveste, e lista as pessoas com filiação incompleta.

A última frase é o controlo de qualidade. Se o assistente disser «18 indivíduos» e você contou 17,
há um fantasma.

Depois valide. Programas gratuitos que abrem GEDCOM: **Gramps** (Windows, Mac, Linux), e a
importação de qualquer programa comercial. Se o ficheiro abrir sem avisos e as pessoas aparecerem
ligadas, está bom. Neste repositório, `tools/gedcom.py` gera e valida GEDCOM a partir do formato
de exemplo em [`../exemplos/familia.json`](../exemplos/familia.json).

## Árvore versus história de família

Duas coisas diferentes, ambas úteis:

- **A árvore** responde a «quem». É estrutura, datas, ligações.
- **A história** responde a «como». É o ofício, a aldeia, a emigração, a casa, a doença, a
  herança.

O método produz as duas. A árvore sem história é uma lista; a história sem árvore é um conto. E a
história é o que a sua mãe vai querer ler.

## Próximo passo

Antes de partilhar seja o que for, leia [08 · Privacidade](08-privacidade.md). Uma árvore publicada
com pessoas vivas é irreversível.
