# CHIEF: an open corpus of human-written building-operations knowledge

TensorBuild Lab, University of Arizona. Working repository, public since 2026-12-24. The paper is a draft that has
not been submitted or peer reviewed, and the corpus text has not been deposited yet.

CHIEF (after the building's chief engineer) is a text corpus for training and evaluating language models that
assist building operators. Version 2 of the corpus follows three rules:

1. every record is human-written and traceable to a named publisher;
2. the licence evidence is read at the source and stored with the record;
3. nothing written by a language model enters the corpus.

The code here finds, collects, screens and audits the sources. The text itself is not in this repository.

## Status (2026-12-24)

| Component | State |
|---|---|
| K, knowledge text (authority grades G1 to G3) | assembled: 5,668 documents, about 87.6 M tokens; 79 % in the open-licence tier |
| Q, human-written questions with answers | 3,839 Kuphaldt worksheet questions and 2,961 NRC examination questions collected; figures not yet extracted |
| C, calculations; D, labelled fault data | carried over from version 1, not rebuilt |
| B, benchmark | not rebuilt; the version 1 benchmark was converted by a model and is excluded |
| R, research-only register | partial |

A manuscript for Advanced Engineering Informatics and its submission files are in `chief/paper/` and
`chief/paper/submission/`. Open before submission: review and rewriting of the AI-drafted text by the authors, a
review of a sample of records by practitioners, a check of the licence review by counsel or the library, and the
data deposit. See `chief/paper/SUBMISSION_CHECKLIST.md`.

## Where things are

| Path | Content |
|---|---|
| `chief/CORPUS_V2_PLAN.md` | gap audit of version 1, design of version 2, source expansion plan |
| `chief/collect/` | one collector per source family and a report per collection run (`REPORT_*.md`) |
| `chief/collect/LICENCE_REVIEW_federal_a.md`, `licence_rules.py` | licence decision rule for US federal documents and its result |
| `chief/process/build_v2.py` | assembles component K: authority grade, exact and near-duplicate removal |
| `chief/audit/` | 148-topic coverage audit and its results by date |
| `chief/paper/` | manuscript, submission files, journal requirements, figures and the statistics the manuscript quotes |
| `chief/eval/rag_utility.py` | retrieval experiment on human-written examination questions |
| `chief/review/` | protocol, sampling and analysis for the human review |
| `chief/sources/` | source inventories with licence notes |
| `chief/CORPUS_CARD.md` | data card of version 1 (kept for the record) |
| `chief/gen/`, `bench/`, `emubas/`, `train/`, `eval/` | version 1 model study (generated question sets, benchmark, emulator, training); not part of corpus version 2 |
| `basfm/`, `dcgym/`, `PROJECT_LOG.md` | earlier directions of the project, kept for the record |

## Rebuild

```
python chief/collect/federal_a.py run wbdg,ecfr,fema,va,fixed,cdc,nist,femp     # US federal sources
python chief/collect/open_b.py ...                                              # see REPORT_open_b.md
python chief/collect/libretexts.py crawl && python chief/collect/libretexts.py build
python chief/collect/skillscommons.py crawl && ... packages && ... packtext && ... build
python -m chief.process.build_v2                                                # component K and paper/stats_v2.json
python chief/audit/topic_audit.py <passages.jsonl> <out.json>
```

Collectors identify themselves, obey robots.txt and crawl delays, and do not work around refusals. Sites
that exclude AI crawlers are not collected. Some hosts refuse the crawler; the reports list them.

## Licence
The code, scripts and documents in this repository are released under the MIT License (see `LICENSE`).
The licence does not cover the corpus text. Each corpus record carries the licence of its source, with the
evidence for it, and the research-only tier may not be redistributed.

## Use of AI tools
The collectors, screening rules and reports were written with an AI coding assistant under the PI's direction.
The assistant also drafted the licence review, which is an evidence record and not legal advice. No corpus
text was written or rewritten by a model.
