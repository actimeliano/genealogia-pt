> English working edition. The Portuguese original in `metodo/` is the source of truth; this
> page keeps the same rules in a shorter form.

# 07 · Tree and GEDCOM

The tree is the output; the log is the process. Do not mix them. A tree should contain what is documented
or probable; hypotheses stay on the leads list, waiting.

## What a person card is

```
P-0012
Name: João (adult surname unknown)
Birth: 26/11/1899, about — date declared in the entry
Baptism: 15/01/1900, Oleiros, Castelo Branco
Mother: Ana de Jesus (P-0013)
Father: not named in the entry
Status: documented (baptism), hypothesis (link to the 1981 death)
Sources: F-oleiros-1900-02
```

Two choices that save years:

- **The status field is not decorative.** It stops a hypothesis from becoming a fact because it was
  copied five times.
- **Use the name in the document.** The name in use goes in a note. One day you will need to find
  "Anna de Jesus", not "Ana de Jesus".

## From log to tree

1. **Collect documented facts** from the log. Each has a citation.
2. **Link them** only where the link is in the document (parentage, marriage, death with parentage).
3. **Leave out** what has no documented link. It will hurt. It is what makes the tree reliable.

## GEDCOM in five minutes

GEDCOM is the format nearly every genealogy program reads and writes. Use **5.5.1**, the most compatible
version. Structure: lines with a level number, a tag, and a value.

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

A boy named João, born and baptised in Oleiros, son of Ana de Jesus. There is no father because the entry
does not name one — and that is how it should be. **An honest GEDCOM has holes.**

Tags you will use:

| Tag | Means |
| --- | --- |
| `INDI` | Individual |
| `FAM` | Family (couple and children) |
| `NAME` | Name, surname in slashes: `João /Ferreira/` |
| `BIRT` / `BAPM` / `DEAT` / `BURI` | Birth, baptism, death, burial |
| `MARR` / `DIV` | Marriage, divorce |
| `DATE` / `PLAC` | Date and place of an event |
| `FAMC` / `FAMS` | Family as child / as spouse |
| `SOUR` + `PAGE` | Source and exact place within it |
| `CHAR UTF-8` | Encoding. Without it, accents break. |

## Dates: how not to lie in a date field

| Situation | Write | Why |
| --- | --- | --- |
| You read the date | `2 DATE 15 JAN 1900` | Exact, documented. |
| You computed from an age | `2 DATE ABT 1866` | Approximate. |
| Only before | `2 DATE BEF 1911` | Upper bound. |
| Only after | `2 DATE AFT 1893` | Lower bound. |
| Known range | `2 DATE BET 1893 AND 1895` | Band. |

Never write an exact date you did not read. `ABT 1866` is information; an invented `12 MAR 1866` is
garbage that propagates forever.

## Places: one convention only

From smallest to largest: `Hamlet, Parish, Municipality, District, Portugal`. If the document only says
"Oleiros", write `Oleiros, Castelo Branco, Portugal` and do not invent the hamlet.

## Sources inside GEDCOM

Every documented fact should carry its source, with the exact place:

```
1 BAPM
2 DATE 15 JAN 1900
2 PLAC Oleiros, Castelo Branco, Portugal
2 SOUR @S1@
3 PAGE fl. 1v, entry no. 2
0 @S1@ SOUR
1 TITL Baptism register 1900, Parish of Oleiros
1 AUTH Castelo Branco District Archive
1 PUBL PT/ADCTB/PRQ/POLR08/001/00012
1 NOTE Image: https://digitarq.arquivos.pt/api/rdigital/dissemination?fileId=39126217 (consulted 29/12/2026).
```

More work. Also the only way anyone can verify a line of your tree in ten years without calling you.

## Asking an assistant

> Convert this list of people and events into valid GEDCOM 5.5.1. Rules: `0 HEAD` with `1 CHAR UTF-8`
> and `1 GEDC / 2 VERS 5.5.1`, identifiers `@P1@`, `@F1@`, `0 TRLR` at the end. Use `ABT` for computed
> dates and add no date that is not in my list. Where the father is missing, do not create a father. At
> the end, tell me how many individuals and families you wrote, and list the people with incomplete
> parentage.

The last sentence is the quality control. If it says "18 individuals" and you counted 17, there is a
ghost.

Then validate. Free programs that open GEDCOM: **Gramps** (Windows, Mac, Linux) and the import of any
commercial program. In this repository, `tools/gedcom.py` generates and validates GEDCOM from the example
format in [`../exemplos/familia.json`](../../exemplos/familia.json).

## Seeing the tree without installing anything

GEDCOM stores; it does not show. To see the result — ancestors as a fan, each card with the citation
behind every fact and the level reached, a timeline with the lives overlapped — there is a second
file, generated from the same JSON:

```bash
python tools/tree.py exemplos/familia.json -o exemplos/arvore.html
```

One HTML file comes out, CSS and JavaScript inside: two clicks, no internet, no account. Every bond
line states what is known — solid for a document read in the image, dashed for probable, dotted for
hypothesis — and the footer counts the living people left out. The example is in
[`../exemplos/arvore.html`](../../exemplos/arvore.html); open it before generating your own.

## Tree versus family history

- **The tree** answers "who". Structure, dates, links.
- **The history** answers "how". The trade, the hamlet, the emigration, the house, the illness, the
  inheritance.

The method produces both. A tree without history is a list; a history without a tree is a tale. And the
history is what your mother will want to read.
