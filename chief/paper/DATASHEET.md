# Datasheet for CHIEF-K version 2.0

Follows the questions of Gebru et al., "Datasheets for datasets" (2021). Numbers are from `chief/paper/stats_v2.json`.

## Motivation
**Purpose.** Text for training, retrieval and evaluation of language models that assist the people who operate and
maintain buildings, in a form others can reuse: human-written, with the publisher, address and licence evidence
stored per record.
**Creators.** TensorBuild Lab, University of Arizona. **Funding.** [to be stated by the authors]

## Composition
**Instances.** Documents: manuals, criteria, guide specification sections, regulation parts, reports, textbook
chapters, course files grouped by course item, and software documentation pages. 5,668 documents, 350.5 M
characters, 55.0 M words (about 87.6 M tokens at 4 characters per token).
**By authority grade.** G1 government and public bodies: 2,591 documents, 86% of the text. G2 textbooks and course
material: 759, 7%. G3 software and schema documentation: 2,318, 7%.
**By licence tier.** A (public domain, attribution licences): 4,997 documents, 68.6 M tokens. A-SA (share-alike):
21, 0.2 M. B (research-only; distributed as a register without text): 650, 18.8 M.
**Is it a sample?** It is what could be listed, screened and collected from sources whose reuse terms could be
read. It is not a random sample of building-operations literature; the reference texts of the trade (society
standards and handbooks, manufacturers' manuals, model codes, commercial courses) are absent for copyright reasons.
**Labels.** Licence tier, basis of the tier, authority grade, document kind, year where known, a keyword relevance
score. No topic labels are distributed.
**Missing information.** 2,858 documents carry no date. Figures, drawings and most equations are not included;
tables are flattened to text.
**Errors and noise.** Extraction faults from PDF (broken tables, headers), some off-topic documents that passed a
title screen, superseded editions. The share of each has not yet been measured by human review.
**Confidential or personal data.** Sources are public documents. E-mail addresses and telephone numbers were
removed from course materials. Author names in documents remain.
**Language and region.** English. Mostly United States federal sources, with United Kingdom, Australian and
International Energy Agency documents.

## Collection
**How.** Per-source collectors list the publisher's documents through an interface, sitemap, index or bounded
crawl, apply screening rules in code, and store the decision for every listed document. Period: November and
December 2026.
**Conduct.** The crawler identifies itself, obeys robots.txt and crawl delays, and does not work around refusals.
Sites that exclude AI crawlers were not collected. Where a publisher allows crawling but its server refuses
non-browser clients, the Internet Archive copy was used and the record says so.
**Who.** The collectors, screening rules and licence rule were written with an AI coding assistant under the
direction of the principal investigator. No crowd workers.
**Consent and rights.** Licence evidence is read at the source and stored. For US federal documents without a
statement, a written rule about authorship decides the tier. The licence review has not been checked by counsel.

## Preprocessing
Text extraction (PyMuPDF, optical character recognition for scans, HTML and office-file parsers); removal of
tables of contents, repeated headers and pages with third-party credits; whitespace normalisation; exact and
near-duplicate removal (MinHash, Jaccard 0.8). No text is rewritten. No language model writes, paraphrases,
translates, summarises or corrects text. Raw files and decisions are kept by the authors.

## Uses
**Intended.** Continued pretraining, retrieval and evaluation for building-operations assistants; study of
licence-aware corpus construction.
**Cautions.** A third of the text is research reports of a government laboratory. Much government text states
design requirements more than operating practice. 26 of 148 audited operations topics are thinly covered
(operator rounds, start-up and shutdown, setpoint resets, alarm management and others). Regulations and criteria
go out of date. The corpus is not a source of current requirements and is not a substitute for a qualified person.
**Not suitable for.** Redistribution of tier B text; uses that the share-alike or attribution terms forbid.

## Distribution
Tier A and A-SA text with metadata; tier B as a register of addresses with build scripts. Licences are those of
the sources, record by record (`ATTRIBUTION.md`). [Repository and DOI to be stated by the authors.]

## Maintenance
Maintained by the TensorBuild Lab. Corrections, takedown requests from rights holders and additions:
[contact to be stated]. Versions are tagged; the assembly script reproduces the statistics from the collected files.
