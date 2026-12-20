---
title: "CHIEF-K: a provenance-tracked corpus of human-written building operations knowledge"
subtitle: "Data descriptor, draft of 20 December 2026"
---

**[OPEN: author list, affiliations, corresponding author]** TensorBuild Lab, University of Arizona

> Items marked **[OPEN]** cannot be completed from the project records and are listed in
> `SUBMISSION_CHECKLIST.md`. Every number in this draft is computed from files named in the text.

## Abstract

Language models that assist building operators need text about how buildings are run, and most of that text is
under copyright. We describe CHIEF-K, a corpus of 5,668 documents (350 million characters, 55 million words,
about 88 million tokens) on the operation and maintenance of building systems, collected only from sources
whose reuse terms could be read and recorded: public-domain government manuals, criteria, specifications and
regulations, openly licensed guidance from public bodies, open textbooks, college course materials and
software documentation. No record was written or rewritten by a language model. Each record carries its
publisher, address, licence, the evidence for that licence, a licence tier and an authority grade. 79% of the
text is in tiers that permit redistribution. A keyword audit over 148 operations topics shows 122 topics with
at least 100,000 tokens from at least ten documents, and names the 26 that open sources do not fill. We report
the discovery and screening counts, the licence decision rule, what was refused or left out, and the checks
that have and have not been made.

## Background & Summary

Building operation is skilled work, and the people who do it are an obvious audience for language-model
assistance: a model that can explain a control sequence, recall a lockout
procedure or reason about a chiller alarm, running on a building's own server. Work on language models for
buildings has grown quickly but has concentrated on energy modelling [1, 2], fault diagnosis on benchmark data
[3], question answering over a single site or a knowledge graph [4, 5], and tests of domain knowledge [6, 7]. A 2026 review of 66 studies of language models for HVAC operation classed none
as ready for industry adoption, three as near-term and 63 as research-only, and found no sustained operational
deployment [8]. Benchmarks for industrial asset operation exist [9], and large numeric datasets exist for load
forecasting [10] and fault detection [11]. What does not exist, to our knowledge, is an open body of the text
an operator is trained on, with rights that allow others to reuse it.

The reason is licensing. The reference texts of the trade are standards and handbooks of professional
societies, manufacturers' manuals, model codes and commercial training courses. Large corpora for model training
are assembled mainly from web crawls and were not built around document-level rights [12, 13], and an audit of
widely used datasets found licence information frequently missing or wrong [14]. Corpora assembled from permissively licensed and
public-domain text show that the alternative is workable [15, 16, 17], and data documentation practice asks
that provenance, collection method and known gaps be published with the data [18, 19, 20].

CHIEF-K applies that approach to one occupational domain. It was built in two versions. Version 1 (November
2026) reached 217 million tokens, but 71% was research papers and 16% was community question-and-answer text;
government manuals and open textbooks, the material closest to operator training, were 4.5% (9.7 million
tokens). An audit of that version against 148 operations topics found 97 topics with under 100,000 tokens of
authoritative text. Version 2, described here, was built to three rules: every record is human-written and
traceable to a named publisher; the licence evidence is read at the source and stored with the record; and
nothing written by a language model enters the corpus. The research papers and community text of version 1
are not part of CHIEF-K.

The result is 5,668 documents in three authority grades (Table 1, Fig. 1). This descriptor reports how the
sources were found and screened, how licences were decided, how the records were assembled, what the corpus
covers and does not cover, and which checks remain to be done. Two smaller components collected under the
same rules, human-written questions with answers, are described with the data records.

**Table 1.** CHIEF-K by source family. Tokens are estimated as characters / 4. Open tier: public domain or a
licence that permits redistribution. Research-only tier: authorship or licence not established.

| Source family | Grade | Documents | Words (M) | Tokens (M) | Open tier (M) | Research-only (M) |
|---|---|---|---|---|---|---|
| US federal manuals, criteria and guidance | G1 | 1,230 | 20.60 | 33.67 | 22.08 | 11.59 |
| NIST research reports | G1 | 733 | 18.73 | 27.95 | 20.93 | 7.02 |
| US federal guide specifications | G1 | 388 | 4.33 | 7.68 | 7.68 | 0.00 |
| Software and schema documentation | G3 | 2,318 | 3.55 | 6.36 | 6.19 | 0.17 |
| Open textbooks | G2 | 587 | 3.28 | 4.83 | 4.83 | 0.00 |
| UK, Australian and IEA public bodies | G1 | 146 | 2.50 | 4.00 | 4.00 | 0.00 |
| US federal regulations | G1 | 94 | 1.35 | 2.14 | 2.10 | 0.04 |
| College course materials | G2 | 172 | 0.63 | 0.99 | 0.99 | 0.00 |
| **Total** | | **5,668** | **54.96** | **87.62** | **68.81** | **18.81** |

![**Fig. 1.** Composition of CHIEF-K by source family and licence tier.](fig1_composition.png)

## Methods

### Scope and topic checklist

The corpus is scoped to the work of the people who run commercial and institutional buildings: operators and
stationary engineers, maintenance technicians, energy managers, commissioning providers and facility managers.
We organised that work into 14 competencies (building systems; controls and automation; daily operation;
maintenance management; troubleshooting and fault detection; indoor environment; energy management and
measurement; safety and compliance; emergencies and resilience; commissioning; planning and budgeting; people
and tenants; sustainability; data and digital tools), drawing on the task statements of the O\*NET database
for eight occupations [21] and on published job-task analyses for building operations
**[OPEN: citation to be verified, see checklist]**. Under the competencies we wrote a checklist of 148 topics,
each with a search pattern (`chief/audit/topic_audit.py`), for example chillers, steam traps, setpoint resets,
lockout/tagout, water treatment, alarm management and operator rounds. The checklist was written by the
authors for this audit and has not yet been reviewed by practitioners.

### Authority grades and licence tiers

Each record carries two independent labels. The authority grade follows the type of publisher:
G1, government and public-body manuals, criteria, specifications, regulations and official guidance;
G2, textbooks and course material by named educators or institutions; G3, official documentation of software,
schemas and protocols. Research papers (G4) and community content (G5) are outside CHIEF-K. Within G1,
reports of a government research laboratory are marked as a separate kind, because they report studies and
are closer in nature to papers than to operating manuals.

The licence tier follows the evidence: A, public domain or a licence allowing reuse with attribution (CC0,
CC BY, the UK Open Government Licence, permissive software licences); A-SA, share-alike; B, research-only,
where the document is on a government or open site but its authorship or terms were not established; C,
excluded. Tier B records are kept so the gap is measurable, and are not to be redistributed.

### Discovery

Sources were identified in two stages. First, an inventory of 203 candidate sources was compiled by web
search in November 2026, with an estimate of size and a first reading of the licence for each
(`chief/sources/`). Second, for every source that entered collection, the reuse statement was read on the
publisher's own pages on the collection date and saved. Documents within a source were listed by the most
complete route the publisher offers, and every listed document received a recorded decision:

- an application interface: the Whole Building Design Guide document catalogue (3,771 documents listed) and
  the eCFR versioner for a fixed list of parts;
- a bibliographic index: OpenAlex [22] for NIST publications, by DOI prefix and 36 title and abstract
  searches (1,371 works);
- a sitemap: the International Energy Agency (1,535 report pages), LibreTexts Workforce (14,543 addresses) and
  SkillsCommons (16,174 items);
- an index or publication list: UK Health and Safety Executive (162 files), Kuphaldt's Modular Electronics
  Learning project (205 files), the FEMA building science library (255);
- a bounded crawl of a site section: the Federal Energy Management Program (450 pages, 507 linked files) and
  CDC and NIOSH topic sections (148);
- the Internet Archive's index of a path, where the publisher's own index is not readable: the Department of
  Veterans Affairs technical library (1,942 files).

The catalogue of open-access books of OAPEN (42,938 records) was screened by title and set aside: 32 English
books named a building system, almost all research monographs.

### Collection conduct

The collectors identify themselves with a project user agent, read and obey robots.txt including crawl
delays [23], wait between requests to a host, and do not impersonate a browser or work around a refusal.
Three consequences shape the corpus. Sites whose robots.txt excludes AI crawlers were not collected, although
their content is public domain or CC BY (the Army Corps of Engineers research library, energystar.gov, and
BCcampus open textbooks). Hosts that answer the project crawler with a refusal were not collected (OSHA
publications, Army Corps engineer manuals, Air Force manuals, the Pressbooks networks, the JRC and World Bank
repositories). Where a publisher permits crawling but its server refuses non-browser clients, the copy held by
the Internet Archive was used and the record says so (Veterans Affairs documents, Australian HVAC factsheets,
chapters of the OSHA Technical Manual). Four requests made to a disallowed SkillsCommons search route before
its robots.txt had been read in full are disclosed; no data from them is used. Table 2 lists what was wanted
and not collected.

**Table 2.** Material identified and not collected.

| Material | Reason |
|---|---|
| ASHRAE standards, handbooks and guidelines; model codes; manufacturers' manuals; commercial training courses | copyright; not requested |
| Army Corps ERDC/CERL technical reports (about 20 M tokens estimated); ENERGY STAR guidance; BCcampus open textbooks | robots.txt excludes AI crawlers or carries a no-training signal |
| OSHA publications; Army Corps engineer manuals; Air Force 32-series manuals; DTIC reports | host refuses the project crawler or was unavailable |
| Pressbooks open-textbook networks (eleven relevant CC BY books) | hosts refuse the crawler; export path disallowed for robots |
| National-laboratory guides, including building re-tuning and commissioning guides; FEMP guides written by laboratories | contractor authorship; permission needed |
| Natural Resources Canada, Singapore BCA, Hong Kong EMSD, IEA EBC annex reports, New Zealand EECA, WHO | terms require permission or forbid commercial reuse |
| No open textbook on boiler operation, power engineering or refrigeration service was found | |

### Screening

Screening was by rule, in code, with the reason stored per document so that a rule can be changed and the
catalogue rebuilt without a new download. Rules act on title, series, document type and, for course
materials, file content. Table 3 gives the counts. The main rules were: for the design guide catalogue,
drawings, templates and space lists out, guide specifications kept for the divisions an operator deals with,
criteria kept by series or a building-systems title, facility types such as airfields and piers out; for
NIST, journal articles, circulars and reference data out, items before 1970 out, a building system or
operations topic in the title; for the IEA, a title screen, then only reports whose PDF itself states CC BY
4.0 without a non-commercial clause (20 of 66; the site's structured data claims CC BY for all); for the UK
safety guidance, kept by subject title (77 of 162).

SkillsCommons, the repository of course materials produced by US community colleges under Department of Labor
grants (2011 to 2018) and required to be CC BY, needed the most screening. Of 16,174 items, 7,320 were
programme paperwork, 6,452 were outside building systems and maintenance trades, 890 were not CC BY and 64
could not be read. A second screen on the remaining 1,448 (topic words in the title or subject, no other field
named in the title, no quiz, video or graphic types) passed 662; 30 items issued in 2023 or later were set
aside because they do not state how they were written. The lessons are filed as archive packages: 244
packages (4.9 GB) of the 188 most relevant items were read in memory. A package holds what the instructor
wrote and what the instructor collected, and the item's licence covers only the first. Sampling the first
build found vendor manuals, publisher slide decks whose copyright line sits in the slide master, federal
booklets stamped with a college's licence footer, encyclopaedia prints and a blog post. File rules were added
for each: a copyright notice naming a third party in the text, slide master or page header; document
properties naming a publisher, vendor or agency; encyclopaedia and web-article markers; and, for PDF files in
packages, a positive sign of grantee authorship (a licence or grant statement in the file, or an office-tool
export that carries the course number or the course author's name). Of 5,568 files in passing items, 728
were kept, in 172 items.

**Table 3.** Documents listed, kept by the screen, and in the collected group before assembly.

| Source | Listed | Kept by screen | In collected group |
|---|---|---|---|
| Whole Building Design Guide catalogue (US defence, NASA, GSA, VA and other criteria and specifications) | 3,771 | 1,223 | |
| NIST publications | 1,371 | 752 | |
| Veterans Affairs technical library | 1,942 | 143 | |
| Federal Energy Management Program | 507 | 104 | |
| FEMA building science library | 255 | 27 | |
| CDC and NIOSH | 148 | 139 | |
| eCFR parts and fixed list | 58 | 58 | |
| *US federal sources, second collection* | *8,052* | *2,446* | *2,270* |
| UK Health and Safety Executive | 162 | 77 | 76 |
| International Energy Agency reports | 1,535 | 74 | 20 |
| Modular Electronics Learning modules | 205 | 78 | 78 |
| OSHA Technical Manual chapters (archive copies) | 23 | 14 | 14 |
| LibreTexts Workforce books | 15 chosen | 8 | 5 |
| SkillsCommons items | 16,174 | 662 | 172 |
| GOV.UK standards, New South Wales and Australian Government guides, one thermodynamics textbook | | | 51 |
| Version 1 groups retained (federal manuals, open textbooks, O\*NET, software documentation) | | | 3,230 |

Of the 2,446 federal documents kept by the screen, 2,429 were downloaded; the group holds 2,270 after removal
of 58 files identical to version 1 documents, 12 non-federal and 10 non-English documents, and files without
extractable text. Three LibreTexts books were held back because their first publisher signals no AI training,
and two version 1 books were held for the same reason during assembly.

### Licence evidence

Three kinds of evidence are distinguished and stored in each record. A statement inside the document is the
strongest. A statement on the publisher's site (a licence page, a tag on each page, or a repository item
record) is recorded with its address and date. For US federal documents without a statement, the question is
authorship, since works of federal employees made as part of their duties have no copyright protection in the
United States (17 U.S.C. 105). A written rule (`chief/collect/licence_rules.py`) was applied to 2,055 such
documents: tier A when the publisher is a federal agency, no outside author, contract or grant number is named
in the first 12,000 or last 8,000 characters, and no copyright notice appears in the front matter; tier B
when a contractor, grantee, outside affiliation or copyright notice is found, and for four series where a
sample showed unattributed outside authorship to be likely. Publisher reuse policies were read where the
agency's pages could be read; where they could not, the basis is the statute alone and is recorded as such.
Documents of the Environmental Protection Agency stay in tier B because its own page limits free use to
non-commercial purposes. Pages that carry a third-party copyright credit are dropped from every document.
The rule was corrected over three rounds of reading front-matter samples; in a final blind sample of 120
promoted documents, the 14 whose opening pages named an organisation were read and all named the agency's own
units. Table 4 gives the basis of the tier for the assembled corpus.

**Table 4.** Basis of the licence tier in CHIEF-K.

| Basis | Tier | Documents | Tokens (M) |
|---|---|---|---|
| Statement inside the document | A | 463 | 15.87 |
| Federal authorship, publisher policy read | A | 753 | 22.31 |
| Federal authorship, statute only | A | 807 | 13.39 |
| Law or regulation | A | 75 | 2.84 |
| Publisher licence page | A, A-SA | 99 | 1.93 |
| Repository item record or licence tag on each page | A, A-SA | 90 | 0.60 |
| Contractor or grantee named | B | 120 | 6.79 |
| Outside affiliation (NIST) | B | 109 | 4.42 |
| Series held back | B | 125 | 3.14 |
| Copyright notice in front matter | B | 22 | 1.39 |
| Version 1 collector record, not re-reviewed | A, A-SA, B | 3,005 | 14.95 |

### Extraction and assembly

Text was extracted from PDF with PyMuPDF, with optical character recognition for scanned files, from HTML
with a parser that removes navigation, and from office files by reading their XML. Tables of contents,
indexes and repeated headers are removed; for multi-module sources, chapters and lines repeated across
modules are cut (2.56 of 11.69 million characters in the Modular Electronics Learning modules). E-mail
addresses and telephone numbers are removed from course materials.

The knowledge component is assembled by `chief/process/build_v2.py`, which reads the collected groups and
records a decision for every dropped record. Of 5,916 input records (89.7 million tokens), 153 under 400
characters were dropped, 42 records of two books were held, 5 exact duplicates were removed by hash of the
case-folded, whitespace-collapsed text, and 48 near duplicates were removed (MinHash of 5-word shingles over
the first 60,000 characters, 128 permutations, estimated Jaccard similarity of 0.8 or more [24]); among
duplicates the copy with the stronger licence tier is kept. Near duplicates were mostly successive editions
of the same criteria document. No text is rewritten at any step, and no relevance filter is applied at
assembly; a relevance score is stored instead.

### Use of AI tools

The collectors, screening rules, licence rule and reports were written with an AI coding assistant (Claude,
Anthropic) working under the direction of the principal investigator, and the assistant drafted this
descriptor from the project records. The assistant read samples during rule-making. No model was used to
write, paraphrase, translate, summarise or correct corpus text. The licence review is an evidence record made
this way; it is not a legal opinion.

## Data Records

**[OPEN: repository and DOI of the deposit.]** The corpus is currently held by the authors as the files
below. The open tiers (A and A-SA, 5,018 documents, 68.8 million tokens) can be deposited with their text;
tier B (650 documents, 18.8 million tokens) can be released only as a register of addresses with the build
scripts.

`K_knowledge.jsonl` holds one record per document: `id`, `group`, `source`, `title`, `url`, `publisher`,
`year`, `license`, `tier`, `licence_basis`, `license_evidence` (the quoted statement or the rule that
applied), `grade`, `kind`, `n_chars`, `n_words`, `relevance`, `sha256`, `notes` (pages dropped, archive
copies, files used) and `text`. `manifest.jsonl` holds the same fields without the text, and
`decisions.jsonl` lists every record dropped at assembly with the reason. A document is a manual, report,
specification section or regulation part; for open textbooks and software documentation it is a chapter or
page, which is why their document counts are high for their size. Document length has a median of 12,586
characters (5th to 95th percentile: 785 to 271,554). By authority grade, G1 is 2,591 documents and 75.4
million tokens (86%), G2 759 and 5.8 million (7%), G3 2,318 and 6.4 million (7%). By date, 4.5 million tokens
are from the 1970s, 9.3 from the 1980s, 8.6 from the 1990s, 12.2 from the 2000s, 14.7 from the 2010s and 20.6
from the 2020s; 17.9 million tokens (2,858 documents, of which 2,300 are software documentation pages) carry no
date.

Two question components were collected under the same rules and are separate files. `kuphaldt_socratic.jsonl`
holds 3,839 questions with the author's answers and teaching notes from Kuphaldt's Socratic Electronics
worksheets (CC BY): 1,160 are usable as text with an answer, 2,656 refer to a figure that has not been
converted, and 399 have no substantive answer. `nrc_gfe.jsonl` holds 2,961 unique multiple-choice questions
from the US Nuclear Regulatory Commission's generic fundamentals examination banks (US Government work): 2,950
are complete, 1,671 are on topics shared with building plant (pumps, valves, heat exchangers, motors,
breakers, sensors, controllers, thermodynamics), and 1,279 of those are complete and need no drawing. The
questions are framed for nuclear plants.

The code is in the project repository: one collector and one report per source family, the licence rule, the
audit and the assembly script.

## Technical Validation

### Coverage

The topic audit counts, for each of the 148 topics, the tokens of passages in which the topic's pattern
matches at least twice, and the number of distinct documents. With a target of 100,000 tokens from at least
ten documents, version 1 met the target for 50 topics, the federal collection raised this to 117, and the
full corpus reaches 122 (Fig. 2); topics under 25,000 tokens fell from 49 to 3. The audit was run on the
collected groups before assembly, which removed 2.1 of 89.7 million tokens.

The 26 topics still under target are not a random remainder. They are operating practice (low delta-T, with
no text at all; start-up and shutdown procedures; operator rounds and logs; setpoint resets; alarm management;
chiller plant optimisation; common HVAC faults; root cause analysis), management (tenant relations, staffing,
space management, capital planning, operator training) and newer subjects (variable refrigerant flow, electric
vehicle charging, building performance standards, point naming and semantic models). The open course
materials added depth to topics already covered (troubleshooting, valves and dampers, lockout/tagout, motors,
refrigeration) and did not reach these. Their reference texts are society guidelines, manufacturers'
literature, association courses and national-laboratory guides (Table 2).

![**Fig. 2.** Authoritative text per topic in version 1 and version 2. Each line is the 148 topics sorted by amount of text within that version; topics with no text are drawn at the axis floor.](fig2_topic_coverage.png)

### Checks made

- Every record has a publisher, an address, a licence field and a recorded basis for its tier (Table 4).
- Licence rule: three rounds of sample reading and a final sample of 120 promoted documents, described above.
- Duplicates: exact and near-duplicate removal with a logged decision per record.
- Third-party material: pages with a third-party credit are dropped from government documents (61 pages in
  the UK safety guidance alone); for course materials, two random samples of kept files (22 and 16) were read
  while the file rules were made. The first found course pages copied from an encyclopaedia, which led to a
  rule; the second found no third-party text. One rule was added after the second sample and no further
  sample has been read.
- Model-written text: no generation step exists in the pipeline. Course-material items issued in 2023 or
  later were set aside, and no kept course item or textbook mentions generative AI.

### Checks not yet made

**[OPEN: these are required before submission; results replace this subsection.]**

- No practitioner has reviewed the topic checklist, the screening rules or a sample of the records.
- No person other than the assistant and the principal investigator has read samples for extraction quality,
  relevance or third-party content, and the samples read were small and were used to make rules, not to
  estimate error rates. A stratified random sample with two independent readers is proposed, reporting for
  each stratum the share of records that are on topic, cleanly extracted and free of third-party material.
- The licence review has not been checked by counsel or by the university library.

## Usage Notes

**Concentration.** NIST research reports are 32% of the corpus. They are public-domain and technically
careful, but they report studies. Counted without them, the federal collection met the topic target for 105
topics, not 117. Users who want operating guidance should filter on `kind`.

**Nature of the text.** Much of the government text is design criteria and guide specifications: it states
what a system must be, more than how to run it. Course materials are slide text, lesson notes and lab
instructions. US federal sources dominate, and with them US practice, units and regulations; the corpus is
English only.

**Relevance.** No relevance filter is applied. A keyword proxy (building-operations terms per 100 words) has
a median of 3.4; 776 documents (10.3 million tokens, 12%) score under 1. The proxy is weak in both
directions. Low scores include physics chapters and software reference pages that use little trade
vocabulary. Off-topic documents that passed a title screen can score above 1: the defence health series
contains specification sections for lockers, furniture and examination equipment (47 documents in the
series), most of which score between 1.5 and 3. The share of off-topic text has not been measured.

**Recent documents and the authorship rule.** 702 documents (15.4 million tokens) are dated 2023 or later,
mostly current revisions of long-standing defence criteria and specifications, regulations and textbook
snapshots. Their authorship by people cannot be verified from the documents. The date rule applied to course
materials was not applied to government publications.

**Licence caveats.** Tier A for 807 documents rests on the statute alone, and an agency manual written by an
unnamed contractor would pass the rule. 3,005 records carried over from version 1 (15.0 million tokens) have
not been through the review; this includes 108 federal documents in tier B. 17 U.S.C. 105 applies in the
United States, and agencies state that foreign copyright may exist. Embedded material copied from a standard
without a credit line is not detected. 368 course-material files carry no licence statement of their own and
rest on the grantee's declaration for the item. The IEA requires credit in its own format and a statement that
a derived work is not endorsed by it. Books first published where the publisher signals no AI training are
held out pending a decision, although their licence permits the use.

**Dates and editions.** Some archived documents are superseded editions, and the date of an archived file is
the capture year. Regulations and criteria change; the corpus is a snapshot and is not a source of current
requirements.

**What the corpus is not.** It has not been shown to improve a model. A benchmark of human-written questions
has not been built from the question components, and the benchmark of version 1, which a model converted from
source passages, is excluded by the rules above.

## Code Availability

The collectors, licence rule, audit, assembly script, per-source reports and the statistics quoted here
(`chief/paper/stats_v2.json`, `table_families.json`) are in the project repository
**[OPEN: public address and archived release]**. The code is Python 3.11 and uses requests, BeautifulSoup,
PyMuPDF and datasketch. Rebuilding from the sources requires that the publishers' sites still answer; raw
listings and decisions are kept so that screening can be repeated offline.

## Acknowledgements

**[OPEN: funding and acknowledgements.]**

## Author contributions

**[OPEN.]**

## Competing interests

**[OPEN.]**

## References

1. Jiang, G., Ma, Z., Zhang, L. & Chen, J. EPlus-LLM: A large language model-based computing platform for automated building energy modeling. *Applied Energy* **367**, 123431 (2024). https://doi.org/10.1016/j.apenergy.2024.123431
2. Zhang, L., Chen, Z. & Ford, V. Advancing building energy modeling with large language models: Exploration and case studies. *Energy and Buildings* **323**, 114788 (2024). https://doi.org/10.1016/j.enbuild.2024.114788
3. Zhang, J., Zhang, C., Lu, J. & Zhao, Y. Domain-specific large language models for fault diagnosis of heating, ventilation, and air conditioning systems by labeled-data-supervised fine-tuning. *Applied Energy* **377**, 124378 (2025). https://doi.org/10.1016/j.apenergy.2024.124378
4. Lee, S., Kang, M., Lee, J. et al. LLM-based Question-Answer Framework for Sensor-driven HVAC System Interaction. Preprint at https://arxiv.org/abs/2507.04748 (2025).
5. Mulayim, O. B., Anwar, A., Saka, U. M. et al. BuildingQA: A Benchmark for Natural Language Question Answering over Building Knowledge Graphs. In *Proc. 12th ACM International Conference on Systems for Energy-Efficient Buildings, Cities, and Transportation (BuildSys '25)* 65–75 (ACM, 2025). https://doi.org/10.1145/3736425.3770097
6. Lu, J., Tian, X., Zhang, C. et al. Evaluation of large language models (LLMs) on the mastery of knowledge and skills in the heating, ventilation and air conditioning (HVAC) industry. *Energy and Built Environment* **6**, 875–892 (2025). https://doi.org/10.1016/j.enbenv.2024.03.010
7. Liang, C., Huang, Z., Wang, H. et al. AECBench: A hierarchical benchmark for knowledge evaluation of large language models in the AEC field. *Advanced Engineering Informatics* **71**, 104314 (2026). https://doi.org/10.1016/j.aei.2026.104314
8. Neubauer, A., Hong, T., Li, H. et al. Large Language Models for HVAC Operations in Building Energy Systems: A Critical Review of Methods, Applications, and Deployment Readiness. Preprint at https://arxiv.org/abs/2609.05314 (2026).
9. Patel, D., Lin, S., Rayfield, J. et al. AssetOpsBench: A Real-World Evaluation Benchmark for AI-Driven Task Automation in Industrial Asset Management. In *Proc. 32nd ACM SIGKDD Conference on Knowledge Discovery and Data Mining V.2 (KDD '26)* 9649–9660 (ACM, 2026). https://doi.org/10.1145/3770855.3817562
10. Emami, P., Sahu, A. & Graf, P. BuildingsBench: A Large-Scale Dataset of 900K Buildings and Benchmark for Short-Term Load Forecasting. In *Advances in Neural Information Processing Systems 36, Datasets and Benchmarks Track* (2023).
11. Granderson, J., Lin, G., Chen, Y. et al. A labeled dataset for building HVAC systems operating in faulted and fault-free states. *Scientific Data* **10**, 342 (2023). https://doi.org/10.1038/s41597-023-02197-w
12. Gao, L., Biderman, S., Black, S. et al. The Pile: An 800GB Dataset of Diverse Text for Language Modeling. Preprint at https://arxiv.org/abs/2101.00027 (2020).
13. Soldaini, L., Kinney, R., Bhagia, A. et al. Dolma: an Open Corpus of Three Trillion Tokens for Language Model Pretraining Research. In *Proc. 62nd Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers)* 15725–15788 (2024). https://doi.org/10.18653/v1/2024.acl-long.840
14. Longpre, S., Mahari, R., Chen, A. et al. A large-scale audit of dataset licensing and attribution in AI. *Nature Machine Intelligence* **6**, 975–987 (2024). https://doi.org/10.1038/s42256-024-00878-8
15. Henderson, P., Krass, M. S., Zheng, L. et al. Pile of Law: Learning Responsible Data Filtering from the Law and a 256GB Open-Source Legal Dataset. In *Advances in Neural Information Processing Systems 35, Datasets and Benchmarks Track* (2022).
16. Min, S., Gururangan, S., Wallace, E. et al. SILO Language Models: Isolating Legal Risk In a Nonparametric Datastore. In *International Conference on Learning Representations* (2024).
17. Langlais, P.-C., Chizhov, P., Arnett, C. et al. Common Corpus: The Largest Collection of Ethical Data for LLM Pre-Training. In *International Conference on Learning Representations* (2026).
18. Gebru, T., Morgenstern, J., Vecchione, B. et al. Datasheets for datasets. *Communications of the ACM* **64**(12), 86–92 (2021). https://doi.org/10.1145/3458723
19. Bender, E. M. & Friedman, B. Data Statements for Natural Language Processing: Toward Mitigating System Bias and Enabling Better Science. *Transactions of the Association for Computational Linguistics* **6**, 587–604 (2018). https://doi.org/10.1162/tacl_a_00041
20. Wilkinson, M. D., Dumontier, M., Aalbersberg, I. J. et al. The FAIR Guiding Principles for scientific data management and stewardship. *Scientific Data* **3**, 160018 (2016). https://doi.org/10.1038/sdata.2016.18
21. National Center for O\*NET Development. O\*NET Database. U.S. Department of Labor, Employment and Training Administration. https://www.onetcenter.org/database.html (CC BY 4.0). **[OPEN: state the release used.]**
22. Priem, J., Piwowar, H. & Orr, R. OpenAlex: A fully-open index of scholarly works, authors, venues, institutions, and concepts. Preprint at https://arxiv.org/abs/2205.01833 (2022).
23. Koster, M., Illyes, G., Zeller, H. & Sassman, L. Robots Exclusion Protocol. RFC 9309 (RFC Editor, 2022). https://doi.org/10.17487/RFC9309
24. Broder, A. Z. On the resemblance and containment of documents. In *Proc. Compression and Complexity of SEQUENCES 1997* 21–29 (IEEE, 1997). https://doi.org/10.1109/SEQUEN.1997.666900
