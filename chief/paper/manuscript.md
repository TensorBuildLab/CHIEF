---
title: "A provenance-tracked knowledge base of human-written text for building operations: acquisition method, licence evidence and evaluation"
---

**[OPEN: author names]**^a,\*^

^a^ **[OPEN: department and postal address]**, University of Arizona, Tucson, AZ, United States

\* Corresponding author. **[OPEN: e-mail address]**

## Abstract

Language models could assist building operators, but the text that holds operating knowledge is mostly under
copyright, and existing studies rely on private or unshareable sources. This paper presents a method for
acquiring such knowledge with recorded evidence, and the knowledge base built with it. Every stage leaves a record:
how a publisher's documents were listed, why each was kept or left out, what evidence supports its licence, and how
authoritative its publisher is. A written rule decides the reuse status of government documents that carry no
statement, and file-level rules separate educators' own material from third-party material packaged with it. The
knowledge base holds 5,668 human-written documents (about 88 million tokens) from government manuals, criteria and
regulations, open textbooks, course materials and software documentation; 79% is redistributable, and no text
was written by a model. Against a checklist of 148 operations topics, 122 reach
100,000 tokens from ten documents, and the 26 that do not are named with the sources that would fill them. In a
retrieval experiment with three small open-weight models on 1,279 human-written examination questions about plant
components, passages from the knowledge base raised accuracy from 52.2% to 56.4% for the smallest model (p = 0.008)
and changed it by -1.6 and +2.2 points for the two larger ones, neither significant; passages from a larger body of
research papers and community text gave no gain. The gains are small. The limits of the evidence
are stated, including checks not yet made by people.

**Keywords:** Knowledge acquisition; Building operations; Provenance; Open licensing; Retrieval-augmented generation; Large language models; Facility management

## 1. Introduction

Operating a building is a knowledge-intensive engineering task. An operator has to know how chillers, boilers, air
handlers and controls behave, what a regulation requires, how to isolate equipment safely and how to read a trend
log, and has to combine that knowledge when something goes wrong. Language models are an obvious aid: a model
that can explain a control sequence or recall a lockout procedure, running on the building's own server. Research
on language models for buildings has grown quickly, but a 2026 review of 66 studies of language models for HVAC
operation classed none as ready for industry adoption, three as near-term and 63 as research-only, and found no
sustained operational deployment [1]. Most work concerns energy modelling [2,3], fault diagnosis on benchmark
data [4], question answering over one site or one knowledge graph [5,6] and tests of domain knowledge [7,8].
Benchmarks exist for industrial asset operation [9], and large numeric datasets exist for load forecasting [10]
and fault detection [11].

What is missing is the knowledge itself in a reusable form: the text an operator is trained on, with rights that
let others use it. The reason is licensing. The reference texts of the trade are standards and handbooks of
professional societies, manufacturers' manuals, model codes and commercial courses. Large text corpora for model
training are assembled mainly from web crawls and were not built around document-level rights [12,13], and an
audit of widely used datasets found licence information frequently missing or wrong [14]. Corpora built from
permissively licensed and public-domain text show that another route exists [15–17], and documentation practice
asks that provenance, collection method and known gaps travel with the data [18–20]. For an engineering
application the question of source also matters for a second reason: a system that retrieves text to support an
answer [21] is only as reliable as the documents it retrieves from, so an operator, an owner or an auditor needs
to know who published each piece of knowledge and with what authority.

This paper treats the construction of such a knowledge base as a knowledge-acquisition problem with an explicit
representation of where each item comes from. Its contributions are:

1. A method for acquiring domain knowledge text in which every decision is recorded: how documents are listed,
   why each is kept or left out, what evidence supports its licence, and how authoritative its publisher is
   (Section 3). The method includes a written rule for deciding the reuse status of government documents that
   carry no statement, and file-level rules for separating an educator's own material from third-party material
   packaged with it.
2. A knowledge base built with the method: 5,668 human-written documents (about 88 million tokens) on the
   operation and maintenance of building systems, each with publisher, address, licence evidence, licence tier and
   authority grade, 79% of it redistributable (Section 4). No record was written or rewritten by a language model.
3. An evaluation of coverage and of use. A checklist of 148 operations topics measures what the knowledge base
   covers and names what open sources cannot supply (Section 5.1). A retrieval experiment with three small
   open-weight models on 1,279 human-written examination questions measures whether the knowledge base improves
   answers, against no retrieval and against a larger body of research papers and community text (Sections 5.2
   to 5.4).

The domain is building operation, but the method addresses a situation common to engineering fields whose
working knowledge sits in standards, manuals and training material under mixed rights.

## 2. Related work

### 2.1. Language models and knowledge resources for building operation

Studies of language models in the building domain have used three kinds of knowledge source. The first is the
model's own parameters, tested with examination-style questions [7,8]. The second is a small private document
set attached to one building or one study: for example a continued-pretraining set of 28 professional documents
for fault diagnosis [4] or the documentation and sensor descriptions of a single commercial HVAC system [5].
The third is a structured model of one building, such as a knowledge graph queried in natural language [6].
None of these is a shared body of operating knowledge. Where the sources are examination questions or standards
of a professional society, the material cannot be redistributed, which prevents others from repeating or extending
the work. The review cited above asks for field-validated benchmarks and for evidence beyond single-site
studies [1]; a shared knowledge base with known rights is a precondition for both.

### 2.2. Corpora with known rights

General training corpora give breadth without document-level provenance [12,13]. Three lines of work address
rights directly: auditing existing datasets for licence and attribution errors [14]; building corpora only from
text whose status is known, such as court and government legal text [15], permissively licensed and
public-domain text held apart from higher-risk text [16], and large collections of public-domain and openly
licensed documents [17]; and documenting datasets so that users can judge fitness for use [18–20]. These works
operate at the scale of the web or of a whole genre and take the licence from metadata or from the source
collection. The setting here differs in two ways. The domain is narrow, so a document's relevance has to be
decided as well as its rights. And much of the most useful material, government technical manuals, carries no
licence statement at all, so its status has to be reasoned from authorship, document by document, with the
reasoning stored.

## 3. Method: knowledge acquisition with recorded evidence

Fig. 1 gives the five stages of the method and what each stage records. The principle is that a reader of the
knowledge base can ask of any record where it came from, why it is there and on what basis it may be reused, and
can ask of any document that is absent whether it was seen and why it was left out.

![**Fig. 1.** Method overview. Solid boxes are the stages; dashed boxes show what each stage records.](fig1_method.png)

### 3.1. Scope and topic checklist

The scope is the work of the people who run commercial and institutional buildings: operators and stationary
engineers, maintenance technicians, energy managers, commissioning providers and facility managers. The work was
organised into 14 competencies (building systems; controls and automation; daily operation; maintenance
management; troubleshooting and fault detection; indoor environment; energy management and measurement; safety
and compliance; emergencies and resilience; commissioning; planning and budgeting; people and tenants;
sustainability; data and digital tools), drawing on the task statements of the O\*NET database for eight
occupations [22]. Under the competencies a checklist of 148 topics was written, each with a search pattern, for
example chillers, steam traps, setpoint resets, lockout/tagout, water treatment, alarm management and operator
rounds. The checklist is the yardstick for coverage in Section 5.1. It was written by the authors and has not yet
been reviewed by practitioners (Section 5.5).

### 3.2. Representation of a knowledge record

Each document is one record. Next to the text the record carries the fields of Table 1. Two of them are
independent judgements that are usually merged or omitted. The *licence tier* says what may be done with the
text and the *licence basis* says on what evidence: tier A is public domain or a licence allowing reuse with
attribution (CC0, CC BY, the UK Open Government Licence, permissive software licences); A-SA is share-alike; B is
research-only, where the document sits on a government or open site but its authorship or terms were not
established. The *authority grade* says what kind of publisher stands behind the text: G1, government and
public-body manuals, criteria, specifications, regulations and official guidance; G2, textbooks and course
material by named educators or institutions; G3, official documentation of software, schemas and protocols.
Research papers (G4) and community content (G5) are outside the knowledge base. Within G1, reports of a
government research laboratory are marked as a separate kind, because they report studies and are closer in
nature to papers than to operating manuals. A retrieval system can filter on these fields, and an answer can cite
them.

**Table 1.** Fields of a knowledge record.

| Field | Content |
|---|---|
| `id`, `title`, `url`, `publisher`, `year` | identity and address of the source document |
| `group`, `source` | collection run and source within it |
| `license`, `tier` | licence identifier; tier A, A-SA or B |
| `licence_basis` | kind of evidence: statement in the document, publisher policy, statute, repository record, or the reason for tier B |
| `license_evidence` | the quoted statement or the rule that applied |
| `grade`, `kind` | authority grade G1 to G3; document kind (manual, guide specification, regulation, research report, textbook, course material, software documentation) |
| `notes` | pages dropped for third-party credits, archive copies, files used |
| `n_chars`, `n_words`, `sha256`, `relevance` | size, hash of the normalised text, keyword relevance score |
| `text` | the extracted text, not rewritten |

### 3.3. Discovery and listing

Sources were identified in two steps. An inventory of 203 candidate sources was compiled by web search, with a
first reading of the licence of each. For every source that entered collection, the reuse statement was then
read on the publisher's own pages on the collection date and saved. Documents within a source were listed by the
most complete route the publisher offers: an application interface (the Whole Building Design Guide document
catalogue, 3,771 documents; the electronic Code of Federal Regulations for a fixed list of parts); a
bibliographic index (OpenAlex [23] for NIST publications, by DOI prefix and 36 title and abstract searches, 1,371
works); a sitemap (International Energy Agency, 1,535 report pages; LibreTexts Workforce, 14,543 addresses;
SkillsCommons, 16,174 items); an index page (UK Health and Safety Executive, 162 files; Modular Electronics
Learning, 205 files; the FEMA building science library, 255); a bounded crawl of a site section (Federal Energy
Management Program, 507 linked files; CDC and NIOSH topic sections, 148); or the Internet Archive's index of a
path where the publisher's own index is not readable (Department of Veterans Affairs technical library, 1,942
files). The raw listing is stored, so that the next stage can be repeated without a new download.

### 3.4. Screening by rule

Screening is done by rules in code, and the reason is stored for every listed document. Rules act on title,
series and document type, and for course materials on file content (Supplementary Table S2). Table 2 gives the
counts. For the design guide catalogue, drawings, templates and space lists are left out, guide specifications are
kept for the divisions an operator deals with, and criteria are kept by series or by a building-systems title.
For NIST, journal articles and reference data are left out and the title must name a building system or an
operations topic. For the International Energy Agency a title screen is followed by a licence condition: the
site's metadata claims CC BY for every report, but only the 20 reports whose PDF itself states CC BY 4.0 without a
non-commercial clause are kept.

Course materials needed file-level rules. SkillsCommons holds the materials that US community colleges produced
under Department of Labor grants from 2011 to 2018, which had to be released under CC BY. Of 16,174 items, 7,320
were programme paperwork, 6,452 were outside building systems and maintenance trades, 890 were not CC BY and 64
could not be read; a second screen on the remaining 1,448 passed 662, and 30 items issued in 2023 or later were
set aside because they do not state how they were written. The lessons are filed as archive packages, which were
read in memory. A package holds what the instructor wrote and what the instructor collected, and the item's
licence covers only the first. Sampling the first build found vendor manuals, publisher slide decks whose
copyright line sits in the slide master, federal booklets stamped with a college's licence footer, encyclopaedia
prints and a blog post. Rules were added for each case: a copyright notice naming a third party in the text,
slide master or page header; document properties naming a publisher, vendor or agency; encyclopaedia and
web-article markers; and, for PDF files in packages, a positive sign that the grantee wrote the file (a licence
or grant statement in it, or an office-tool export carrying the course number or the course author's name). Of
5,568 files in passing items, 728 were kept, in 172 items (Supplementary Table S3).

**Table 2.** Documents listed, kept by the screen, and present in the collected group before assembly.

| Source | Listed | Kept by screen | Collected group |
|---|---|---|---|
| Whole Building Design Guide catalogue | 3,771 | 1,223 | |
| NIST publications | 1,371 | 752 | |
| Veterans Affairs technical library | 1,942 | 143 | |
| Federal Energy Management Program | 507 | 104 | |
| FEMA building science library | 255 | 27 | |
| CDC and NIOSH | 148 | 139 | |
| Federal regulations and a fixed list | 58 | 58 | |
| US federal sources, second collection (total) | 8,052 | 2,446 | 2,270 |
| UK Health and Safety Executive | 162 | 77 | 76 |
| International Energy Agency reports | 1,535 | 74 | 20 |
| Modular Electronics Learning modules | 205 | 78 | 78 |
| OSHA Technical Manual chapters | 23 | 14 | 14 |
| LibreTexts Workforce books | 15 | 8 | 5 |
| SkillsCommons items | 16,174 | 662 | 172 |
| GOV.UK standards, New South Wales and Australian Government guides, one thermodynamics textbook | | | 51 |
| First collection: federal manuals, open textbooks, O\*NET, software documentation | | | 3,230 |

Of the 2,446 federal documents kept by the screen, 2,429 were downloaded; the group holds 2,270 after removal of
58 files identical to documents of the first collection, 12 non-federal and 10 non-English documents, and files
without extractable text. The first collection was made one month earlier with the same conduct and simpler
screens; its research papers and community text are not part of the knowledge base.

### 3.5. Licence evidence and the authorship rule

Three kinds of evidence are distinguished. A statement inside the document is the strongest. A statement on the
publisher's site (a licence page, a tag on each page, or a repository item record) is recorded with its address
and date. For US federal documents without a statement the question is authorship, because works prepared by
federal employees as part of their duties have no copyright protection in the United States [24]. A written rule
was applied to 2,055 such documents. A document goes to tier A when the publisher is a federal agency, no outside
author, contract or grant number is named in the first 12,000 or last 8,000 characters, and no copyright notice
appears in the front matter. It goes to tier B when a contractor, grantee, outside affiliation or copyright
notice is found, and for four series where a sample showed unattributed outside authorship to be likely.
Publisher reuse policies were read where the agency's pages could be read; where they could not, the basis is
recorded as the statute alone. Documents of the Environmental Protection Agency stay in tier B because its own
page limits free use to non-commercial purposes. Pages that carry a third-party credit are dropped from every
document. The rule was corrected over three rounds of reading front-matter samples; in a final blind sample of
120 promoted documents, the 14 whose opening pages named an organisation were read and all named the agency's own
units. Table 3 gives the basis of the tier for the assembled knowledge base, and Supplementary Table S4 the result
by agency.

**Table 3.** Basis of the licence tier in the knowledge base. Tokens are estimated as characters / 4.

| Basis | Tier | Documents | Tokens (million) |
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
| Record of the first collection, not re-reviewed | A, A-SA, B | 3,005 | 14.95 |

### 3.6. Extraction and assembly

Text is extracted from PDF files, with optical character recognition for scans, from HTML with removal of
navigation, and from office files by reading their XML. Tables of contents, indexes and repeated headers are
removed, and for multi-module sources the chapters and lines repeated across modules are cut. E-mail addresses
and telephone numbers are removed from course materials. Assembly reads the collected groups and records a
decision for every dropped record. Of 5,916 input records (89.7 million tokens), 153 under 400 characters were
dropped, 42 records of two books were held (Section 3.7), 5 exact duplicates were removed by hash of the
case-folded, whitespace-collapsed text, and 48 near duplicates were removed (MinHash of 5-word shingles over the
first 60,000 characters, 128 permutations, estimated Jaccard similarity of at least 0.8 [25]); among duplicates the
copy with the stronger licence tier is kept. No text is rewritten at any stage, and no model is used to write,
paraphrase, translate, summarise or correct text. No relevance filter is applied at assembly; a keyword
relevance score is stored instead.

### 3.7. Collection conduct

The collectors identify themselves with a project user agent, obey robots.txt including crawl delays [26], wait
between requests to a host and do not impersonate a browser or work around a refusal. This shapes the result.
Sites whose robots.txt excludes AI crawlers were not collected although their content is public domain or
CC BY, and books first published on such a site were held out even where a copy on another host is openly
readable. Hosts that refuse the project crawler were not collected. Where a publisher permits crawling but its
server refuses non-browser clients, the copy held by the Internet Archive was used and the record says so. Four
requests made to a disallowed search route of one repository before its robots.txt had been read in full are
disclosed; no data from them is used. Supplementary Table S1 lists the material that was identified and not
collected, with the reason for each. It includes the Army Corps of Engineers research reports, ENERGY STAR
guidance, OSHA publications, national-laboratory guides written under contract, and the copyrighted reference
texts of the trade.

### 3.8. Use of an AI assistant in the research

The collectors, screening rules, licence rule and analysis code were written with an AI coding assistant (Claude,
Anthropic) working under the direction of the authors, and the assistant read samples during rule-making. This is
part of the method and is reported as such: the rules are code, every decision is stored, and the checks in
Section 5.5 state which were made by the assistant and which by people. The assistant was not used to produce
knowledge text.

## 4. The knowledge base

The assembled knowledge base holds 5,668 documents, 350 million characters and 55 million words, about 88 million
tokens at four characters per token (Table 4, Fig. 2). Government and public-body text (G1) is 2,591 documents
and 86% of the text; textbooks and course material (G2) are 759 documents and 7%; software and schema
documentation (G3) is 2,318 pages and 7%. Tiers A and A-SA, which can be redistributed, hold 5,018 documents and
68.8 million tokens (79%); tier B holds 650 documents and 18.8 million tokens and is released only as a register
of addresses. A document is a manual, report, specification section or regulation part; for textbooks and
software documentation it is a chapter or page. Document length has a median of 12,586 characters (5th to 95th
percentile: 785 to 271,554). By date, 4.5 million tokens are from the 1970s, 9.3 from the 1980s, 8.6 from the
1990s, 12.2 from the 2000s, 14.7 from the 2010s and 20.6 from the 2020s; 17.9 million tokens carry no date, most
of them software documentation pages.

**Table 4.** The knowledge base by source family. Tokens are estimated as characters / 4.

| Source family | Grade | Documents | Words (million) | Tokens (million) | Open tiers | Tier B |
|---|---|---|---|---|---|---|
| US federal manuals, criteria and guidance | G1 | 1,230 | 20.60 | 33.67 | 22.08 | 11.59 |
| NIST research reports | G1 | 733 | 18.73 | 27.95 | 20.93 | 7.02 |
| US federal guide specifications | G1 | 388 | 4.33 | 7.68 | 7.68 | 0.00 |
| Software and schema documentation | G3 | 2,318 | 3.55 | 6.36 | 6.19 | 0.17 |
| Open textbooks | G2 | 587 | 3.28 | 4.83 | 4.83 | 0.00 |
| UK, Australian and IEA public bodies | G1 | 146 | 2.50 | 4.00 | 4.00 | 0.00 |
| US federal regulations | G1 | 94 | 1.35 | 2.14 | 2.10 | 0.04 |
| College course materials | G2 | 172 | 0.63 | 0.99 | 0.99 | 0.00 |
| Total | | 5,668 | 54.96 | 87.62 | 68.81 | 18.81 |

![**Fig. 2.** Composition of the knowledge base by source family and licence tier.](fig2_composition.png)

Two smaller components of human-written questions with answers were collected under the same rules and are used
in Section 5: 3,839 questions with the author's answers from the Socratic Electronics worksheets of Kuphaldt
(CC BY), and 2,961 unique multiple-choice questions from the generic fundamentals examination banks of the US
Nuclear Regulatory Commission [27], a US Government work. Neither is part of the knowledge text.

## 5. Evaluation

### 5.1. Coverage of operations topics

For each of the 148 topics the audit counts the tokens of passages in which the topic's pattern matches at least
twice, and the number of distinct documents. The target is 100,000 tokens from at least ten documents. The first
collection, which was dominated by research papers, met the target for 50 topics with its government and textbook
text. The second federal collection raised this to 117, and the full knowledge base reaches 122 (Fig. 3); topics
with under 25,000 tokens fell from 49 to 3. The audit was run on the collected groups before assembly, which
removed 2.1 of 89.7 million tokens.

![**Fig. 3.** Authoritative text per topic in the first collection (version 1) and in the knowledge base (version 2). Each line is the 148 topics sorted by amount of text within that version; topics with no text are drawn at the axis floor.](fig3_topic_coverage.png)

The 26 topics still under target are not a random remainder (Supplementary Table S5). They are operating
practice (low delta-T syndrome, for which no text was found; start-up and shutdown procedures; operator rounds
and logs; setpoint resets; alarm management; chiller plant optimisation; common HVAC faults; root cause
analysis), management (tenant relations, staffing, space management, capital planning, operator training) and
newer subjects (variable refrigerant flow, electric vehicle charging, building performance standards, point
naming and semantic models). Open course materials deepened topics that were already covered, such as
troubleshooting, valves and dampers, lockout/tagout, motors and refrigeration, and did not reach these. Their
reference texts are society guidelines, manufacturers' literature, association courses and national-laboratory
guides, all in Supplementary Table S1. The audit therefore gives a measured statement of what openly reusable
sources can and cannot supply for this domain.

### 5.2. Retrieval experiment: design

The second evaluation asks whether the knowledge base is useful to a model that answers questions. The questions
are the 1,279 multiple-choice questions of the NRC banks [27] that are complete, need no drawing and are on topics
shared with building plant: sensors and detectors (175), pumps (170), motors and generators (134), steam (123),
fluid statics and dynamics (106), valves (94), breakers, relays and disconnects (87), heat transfer and heat
exchangers (148 in two topic groups), demineralisers and ion exchangers (79), controllers and positioners (59)
and thermodynamics (104 in four topic groups). They were written by examiners for the licensing of plant
operators, each has four options and a published key, and they are not in the knowledge text. They are framed for
nuclear power plants; Section 6 returns to this.

Four conditions are compared with the model, the prompt and the settings held fixed: closed book; retrieval from
the knowledge base, all tiers; retrieval from its open tiers only, which is what a third party can obtain; and
retrieval from the general text of the first collection, that is, open-access research papers on building
operation, Wikipedia articles and Stack Exchange threads after cleaning (201 million tokens, 820,447 passages).
The last condition tests whether authority-graded text is worth more than a larger amount of topical text of
mixed origin. Retrieval is deliberately simple so that the comparison is about the text and not the retriever:
passages of about 1,200 characters (337,549 for the knowledge base), BM25 ranking [28] with *k*~1~ = 1.2 and
*b* = 0.75 implemented with scikit-learn [29], the question and its options as the query, and the five
top-ranked passages placed before the question. A passage that repeats ten consecutive words of the question is
not used; this removed one passage per condition.

Three open-weight models of one family were used, Qwen3.5 with about 2, 4 and 9 billion parameters [30], served
locally with vLLM [31] on one GPU; small models are the ones that can run on a building's own server. The models'
separate reasoning mode was off, the temperature was 0 and the output limit was 4,096 tokens; the prompt asks the
model to reason before it answers. When an output had no answer line, usually because it reached the limit, the
model was asked once, with its own output in the conversation, to state its final answer, and the reply was
constrained to continue an answer line. Two pilot runs were stopped because of cut-off answers and are not used:
one with the reasoning mode on and a limit of 8,000 tokens (163 of the first 974 closed-book answers of one model
cut off), and one with the reasoning mode off, a limit of 2,048 tokens and no follow-up (one model, closed book and
knowledge-base retrieval complete; 191 of 1,279 answers cut off in each, and 67.7% and 68.3% correct with cut-off
answers counted as wrong). The protocol was then fixed and all conditions were run once. The prompts are given in Supplementary Text S6. The answer is the letter on the final line; an output
without one counts as wrong. Accuracy is reported with 95% Wilson intervals [32], and conditions are compared on
the same questions with the exact McNemar test [33].

### 5.3. Retrieval experiment: results

Table 5 and Fig. 4 give the accuracy of each model in each condition, and Table 6 the paired comparisons.

**Table 5.** Accuracy on 1,279 questions, in per cent, with 95% Wilson interval. Follow-ups: outputs without an answer line, for which the final answer was requested.

| Model | Condition | Correct | Accuracy | 95% interval | Follow-ups |
|---|---|---|---|---|---|
| Qwen3.5-2B | Closed book | 668 | 52.2 | 49.5 to 55.0 | 154 |
| | Knowledge base, all tiers | 721 | 56.4 | 53.6 to 59.1 | 237 |
| | Knowledge base, open tiers | 692 | 54.1 | 51.4 to 56.8 | 215 |
| | Papers, Wikipedia, Stack Exchange | 650 | 50.8 | 48.1 to 53.6 | 229 |
| Qwen3.5-4B | Closed book | 997 | 78.0 | 75.6 to 80.1 | 67 |
| | Knowledge base, all tiers | 977 | 76.4 | 74.0 to 78.6 | 104 |
| | Knowledge base, open tiers | 988 | 77.2 | 74.9 to 79.5 | 80 |
| | Papers, Wikipedia, Stack Exchange | 964 | 75.4 | 72.9 to 77.7 | 78 |
| Qwen3.5-9B | Closed book | 1,045 | 81.7 | 79.5 to 83.7 | 70 |
| | Knowledge base, all tiers | 1,073 | 83.9 | 81.8 to 85.8 | 66 |
| | Knowledge base, open tiers | 1,065 | 83.3 | 81.1 to 85.2 | 78 |
| | Papers, Wikipedia, Stack Exchange | 1,039 | 81.2 | 79.0 to 83.3 | 61 |

![**Fig. 4.** Accuracy of three models on 1,279 examination questions in four conditions, with 95% intervals.](fig4_retrieval.png)

**Table 6.** Paired comparisons on the same questions: difference in percentage points (questions answered correctly only in the first condition / only in the second) and the exact McNemar *p* value, not corrected for multiple comparisons. Pooled: the three models together, sign-flip permutation test on per-question differences; this analysis was not planned before the runs.

| Comparison | Qwen3.5-2B | Qwen3.5-4B | Qwen3.5-9B | Pooled |
|---|---|---|---|---|
| Knowledge base against closed book | +4.1 (221 / 168), *p* = 0.008 | -1.6 (117 / 137), *p* = 0.23 | +2.2 (115 / 87), *p* = 0.057 | +1.6, *p* = 0.051 |
| Open tiers against closed book | +1.9 (208 / 184), *p* = 0.25 | -0.7 (128 / 137), *p* = 0.62 | +1.6 (117 / 97), *p* = 0.19 | +0.9, *p* = 0.29 |
| Papers and community text against closed book | -1.4 (197 / 215), *p* = 0.40 | -2.6 (109 / 142), *p* = 0.043 | -0.5 (98 / 104), *p* = 0.73 | -1.5, *p* = 0.066 |
| Knowledge base against papers and community text | +5.6 (243 / 172), *p* < 0.001 | +1.0 (129 / 116), *p* = 0.44 | +2.7 (116 / 82), *p* = 0.019 | +3.1, *p* < 0.001 |
| Knowledge base against its open tiers | +2.3 (154 / 125), *p* = 0.093 | -0.9 (79 / 90), *p* = 0.44 | +0.6 (68 / 60), *p* = 0.54 | |

Three statements can be made, with their limits. First, retrieval from the knowledge base helped the smallest
model: accuracy rose from 52.2% to 56.4% (*p* = 0.008). For the 4B model it fell by 1.6 points and for the 9B model
it rose by 2.2 points; neither change is significant, and pooled over the three models the gain is 1.6 points
(*p* = 0.051). Second, retrieval from the larger body of research papers and community text did not help any
model; the point estimate is negative for all three. Third, the knowledge base was better than that text for all
three models, by 5.6, 1.0 and 2.7 points, significantly for two of them and in the pooled test. With a Holm
correction over the fifteen per-model comparisons, only the first of these, the knowledge base against papers and
community text for the 2B model, stays below 0.05. Restricting retrieval to the open tiers gave point estimates
between the closed-book and the all-tier results, and no difference between the open tiers and all tiers is
significant.

The effects are small. The two larger models answer about four in five of these questions without any
reference, so there is little room for a keyword retriever to add. The evidence supports the claim that
authority-graded text is the better retrieval source of the two for this task, and it supports a benefit over no
retrieval for a 2B model only.

### 5.4. Qualitative observations

Reading the retrieved passages and the changed answers explains the pattern. Of the 6,395 passages retrieved from
the knowledge base, 4,068 came from government manuals, criteria and guidance, 1,161 from open textbooks, 454 from
government research reports and 421 from guide specifications; 2,514 (39%) came from one series, the DOE
Fundamentals Handbooks [34], which were written to train operators of the Department of Energy's nuclear facilities
and so match the questions in subject and level. Passages from tier B were 9% of the total. The retrieval from
general text drew 2,700 passages from Wikipedia, 2,118 from Stack Exchange and 1,577 from research papers.

Retrieval helped where a passage states the fact a question asks for. A question on the difference between a
relief valve and a safety valve retrieves the handbook section that defines both, and the 2B model, wrong without
it, answers correctly. By topic, the 2B model gained most on breakers, relays and disconnects (36% to 52%),
demineralisers and ion exchangers (57% to 71%) and thermodynamic processes (31% to 41%). The correct option
appears word for word in a retrieved passage for only 28 questions, so the gain is not copying.

Retrieval hurt where the question is a scenario with numbers. Keyword ranking then matches the numbers and units:
a question about a throttled valve passing 800 gallons per minute retrieves a guide specification for aviation
fuel control valves and a test procedure for underground steam pipe, and a model that answered correctly without
them is drawn to a wrong option. The 4B model lost most on controllers and positioners (97% to 88%), fluid statics
and dynamics (84% to 75%) and heat transfer (70% to 62%), topics with many such questions. For the 2B model,
retrieval also lengthened the outputs: 237 answers needed the follow-up request against 154 in the closed-book
condition.

Two consequences follow for the use of such a knowledge base. The record fields matter at retrieval time: a
retriever that could prefer operating manuals and textbooks over specifications for a conceptual question would
avoid the worst mismatches, and the kind and grade fields allow that; this was not tested. And a keyword retriever
is a floor, not an estimate of what the text can give.

### 5.5. Checks of the knowledge base

Checks made. Every record has a publisher, an address, a licence field and a recorded basis for its tier
(Table 3). The licence rule went through three rounds of sample reading and a final sample of 120 promoted
documents (Section 3.5). Exact and near duplicates are removed with a logged decision. Pages with a third-party
credit are dropped from government documents. For course materials, two random samples of kept files (22 and 16)
were read by the AI assistant while the file rules were made: the first found course pages copied from an
encyclopaedia, which led to a rule; the second found no third-party text. No generation step exists in the
pipeline, course items issued in 2023 or later were set aside, and no kept course item or textbook mentions
generative AI.

Review by people. **[OPEN: results of the human review. Protocol: a stratified random sample of 240 documents, 30
from each of the eight source families of Table 4, one excerpt of about 1,500 characters per document, read
independently by two reviewers, at least one a practitioner. Each record is scored for relevance to operator work
(yes, partly, no), extraction quality (clean, minor faults, unusable), visible third-party material and any sign
of model-written text. Reported: shares with 95% intervals per family, corpus figures weighted by family size,
and agreement between reviewers (percentage and Cohen's kappa). A practitioner also reviews the 148-topic
checklist. The sample, workbooks and analysis script are prepared; the review has not been done.]**

## 6. Discussion

**What the method contributes.** Each stage leaves a record that can be inspected and rerun: the listing, the
screening decision, the licence evidence, the assembly decision. This made three things possible that a crawl
with a topical filter does not give. Errors could be found and corrected by rule, as with the instructor
packages, where the first build held about as much third-party text as original text. The gap could be stated: a
topic is thin either because no one has written openly about it or because the text exists and is held back by
rights or by a publisher's wish, and Supplementary Table S1 says which. And a user can choose a risk level, for
example only records whose licence statement is inside the document (15.9 million tokens), without redoing the
work.

**Generality.** Nothing in the record schema or the stages is specific to buildings. The situation it addresses,
working knowledge spread over government manuals without licence statements, openly licensed teaching material
mixed with third-party material, and reference standards under copyright, also holds in water and wastewater
treatment, power plant operation, industrial maintenance and transport infrastructure. The authorship rule
applies to US federal documents; other jurisdictions need their own rule, and the UK and Australian sources here
show the simpler case of an explicit government licence. Scalability was tested to 26,000 listed documents and
one repository of 16,000 items; the limiting factor was crawl delay, not computation.

**Limits of the knowledge base.** NIST research reports are 32% of the text; they are careful and public domain,
but they report studies, and without them the federal collection met the topic target for 105 topics instead of
117. Much government text is design criteria and guide specifications, which state what a system must be more
than how to run it. US federal sources dominate, and with them US practice, units and regulations; the text is
English only. No relevance filter is applied: a keyword score is stored, but it is weak in both directions, and
off-topic documents that passed a title screen remain, for example 47 specification sections of the defence
health series, several on furniture and lockers. The share of off-topic text has not been measured; the human
review of Section 5.5 will measure it. 702 documents (15.4 million tokens) are dated 2023 or later, mostly current
revisions of long-standing defence criteria, regulations and textbook snapshots; that people wrote them cannot be
verified from the documents, and the date rule applied to course materials was not applied to government
publications.

**Limits of the licence evidence.** The review is an evidence record and not a legal opinion, and it has not been
checked by counsel. Tier A for 807 documents rests on the statute alone, and an agency manual written by an
unnamed contractor would pass the rule. 3,005 records of the first collection (15.0 million tokens) have not been
through the rule. The statute applies in the United States, and agencies state that foreign copyright may exist.
Material copied into a document from a standard without a credit line is not detected. 368 course files carry no
licence statement of their own and rest on the grantee's declaration for the item.

**Limits of the evaluation.** The coverage audit counts keyword matches, so it measures mention and not depth or
correctness. The questions of the retrieval experiment are written for nuclear plant operators; they cover
components and physics shared with building plant, and they do not test building-specific practice such as
control sequences, comfort complaints or energy management. They are multiple choice. The experiment measures
retrieval with one ranking function and three models of one family, and it says nothing about training a model
on the text. A benchmark of human-written questions on building operation does not yet exist in open form;
building one from the question components is the next step.

## 7. Conclusions

Knowledge for operating buildings is spread over government manuals that carry no licence statement, open teaching
material mixed with third-party material, and reference texts under copyright. This paper treated the collection
of that knowledge as an acquisition problem in which the evidence is part of the result. The method records, for
every source document, how it was found, why it was kept or left out, on what basis it may be reused and what kind
of publisher stands behind it. Applied to building operation it produced 5,668 human-written documents, 79% of
them redistributable, covering 122 of 148 operations topics at the target depth, and a named list of the sources
that would be needed for the other 26.

The evaluation gives a qualified answer on usefulness. On human-written examination questions about plant
components, retrieval from the knowledge base improved a 2B-parameter model by four points, did not reliably change
two larger models, and was better than retrieval from a larger body of research papers and community text. The
questions come from nuclear plant operator licensing, a keyword retriever was used, and review of the records by
practitioners is still to be done.

Three steps follow. The first is the review by people set out in Section 5.5 and a check of the licence rule by
counsel. The second is a benchmark of human-written questions on building operation itself, so that the knowledge
base can be tested on the practice it is meant to support. The third is permission for the national-laboratory and
society material that the coverage audit shows to be missing; the record of what was asked for and refused is the
starting point for that work.

## CRediT authorship contribution statement

**[OPEN: one line per author with CRediT roles. Roles that apply to this work: Conceptualization; Methodology;
Software; Validation; Formal analysis; Investigation; Data curation; Writing – original draft; Writing – review
and editing; Visualization; Supervision; Project administration; Funding acquisition.]**

## Declaration of competing interest

**[OPEN: the statement produced by Elsevier's declarations tool. If nothing applies: "The authors declare that they
have no known competing financial interests or personal relationships that could have appeared to influence the
work reported in this paper."]**

## Funding

**[OPEN: "This work was supported by ... [grant numbers ...]." or, if none: "This research did not receive any
specific grant from funding agencies in the public, commercial, or not-for-profit sectors."]**

## Data availability

**[OPEN: repository and DOI.]** The open tiers of the knowledge base (tiers A and A-SA: text and all record
fields), the register of tier B records (all fields without the text), the two question components, the assembly
decisions, an attribution file with the credit line each licence requires and a datasheet are deposited at
**[OPEN: DOI]**. The text of tier B cannot be shared because the right to redistribute it was not established;
the register and the collection code allow it to be rebuilt from the publishers' sites. The collection,
screening, assembly, audit and experiment code and the per-source collection reports are at **[OPEN: repository
address and archived release]**.

## Acknowledgements

**[OPEN: acknowledgements, or delete this section.]**

## Declaration of generative AI and AI-assisted technologies in the manuscript preparation process

During the preparation of this work the authors used Claude (Anthropic) to write and run the collection,
screening, assembly and analysis software described in Section 3.8, to produce the figures from the data with
plotting scripts, and to draft the text of this manuscript from the project records. **[OPEN: to be confirmed by
the authors after their own review and editing of the full text:]** After using this tool, the authors reviewed
and edited the content as needed and take full responsibility for the content of the published article.

## References

[1] A. Neubauer, T. Hong, H. Li, M. Yu, A. Darbandi, Y. Fürst, M. Kriegel, Large language models for HVAC operations in building energy systems: A critical review of methods, applications, and deployment readiness, arXiv preprint (2026). https://doi.org/10.48550/arXiv.2609.05314.

[2] G. Jiang, Z. Ma, L. Zhang, J. Chen, EPlus-LLM: A large language model-based computing platform for automated building energy modeling, Appl. Energy 367 (2024) 123431. https://doi.org/10.1016/j.apenergy.2024.123431.

[3] L. Zhang, Z. Chen, V. Ford, Advancing building energy modeling with large language models: Exploration and case studies, Energy Build. 323 (2024) 114788. https://doi.org/10.1016/j.enbuild.2024.114788.

[4] J. Zhang, C. Zhang, J. Lu, Y. Zhao, Domain-specific large language models for fault diagnosis of heating, ventilation, and air conditioning systems by labeled-data-supervised fine-tuning, Appl. Energy 377 (2025) 124378. https://doi.org/10.1016/j.apenergy.2024.124378.

[5] S. Lee, M. Kang, J. Lee, S. Lee, D. Kim, J. Hong, J. Shin, P. Zhang, J. Ko, LLM-based question-answer framework for sensor-driven HVAC system interaction, arXiv preprint (2025). https://doi.org/10.48550/arXiv.2507.04748.

[6] O.B. Mulayim, A. Anwar, U.M. Saka, L. Paul, A. Prakash, G. Fierro, M. Pritoni, M. Bergés, BuildingQA: A benchmark for natural language question answering over building knowledge graphs, in: Proceedings of the 12th ACM International Conference on Systems for Energy-Efficient Buildings, Cities, and Transportation (BuildSys '25), ACM, New York, 2025, pp. 65–75. https://doi.org/10.1145/3736425.3770097.

[7] J. Lu, X. Tian, C. Zhang, Y. Zhao, J. Zhang, W. Zhang, C. Feng, J. He, J. Wang, F. He, Evaluation of large language models (LLMs) on the mastery of knowledge and skills in the heating, ventilation and air conditioning (HVAC) industry, Energy Built Environ. 6 (2025) 875–892. https://doi.org/10.1016/j.enbenv.2024.03.010.

[8] C. Liang, Z. Huang, H. Wang, et al., AECBench: A hierarchical benchmark for knowledge evaluation of large language models in the AEC field, Adv. Eng. Inform. 71 (2026) 104314. https://doi.org/10.1016/j.aei.2026.104314.

[9] D. Patel, S. Lin, J. Rayfield, N. Zhou, C. Shyalika, S.R. Yarrabothula, R. Vaculin, N. Martinez, F. O'Donncha, J. Kalagnanam, AssetOpsBench: A real-world evaluation benchmark for AI-driven task automation in industrial asset management, in: Proceedings of the 32nd ACM SIGKDD Conference on Knowledge Discovery and Data Mining V.2 (KDD '26), ACM, New York, 2026, pp. 9649–9660. https://doi.org/10.1145/3770855.3817562.

[10] P. Emami, A. Sahu, P. Graf, BuildingsBench: A large-scale dataset of 900K buildings and benchmark for short-term load forecasting, in: Advances in Neural Information Processing Systems 36, Datasets and Benchmarks Track, 2023.

[11] J. Granderson, G. Lin, Y. Chen, A. Casillas, J. Wen, Z. Chen, P. Im, S. Huang, J. Ling, A labeled dataset for building HVAC systems operating in faulted and fault-free states, Sci. Data 10 (2023) 342. https://doi.org/10.1038/s41597-023-02197-w.

[12] L. Gao, S. Biderman, S. Black, et al., The Pile: An 800GB dataset of diverse text for language modeling, arXiv preprint (2020). https://doi.org/10.48550/arXiv.2101.00027.

[13] L. Soldaini, R. Kinney, A. Bhagia, et al., Dolma: An open corpus of three trillion tokens for language model pretraining research, in: Proceedings of the 62nd Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers), Association for Computational Linguistics, Bangkok, 2024, pp. 15725–15788. https://doi.org/10.18653/v1/2024.acl-long.840.

[14] S. Longpre, R. Mahari, A. Chen, et al., A large-scale audit of dataset licensing and attribution in AI, Nat. Mach. Intell. 6 (2024) 975–987. https://doi.org/10.1038/s42256-024-00878-8.

[15] P. Henderson, M.S. Krass, L. Zheng, N. Guha, C.D. Manning, D. Jurafsky, D.E. Ho, Pile of Law: Learning responsible data filtering from the law and a 256GB open-source legal dataset, in: Advances in Neural Information Processing Systems 35, Datasets and Benchmarks Track, 2022.

[16] S. Min, S. Gururangan, E. Wallace, W. Shi, H. Hajishirzi, N.A. Smith, L. Zettlemoyer, SILO language models: Isolating legal risk in a nonparametric datastore, in: International Conference on Learning Representations (ICLR 2024), 2024.

[17] P.-C. Langlais, P. Chizhov, C. Arnett, C. Rosas-Hinostroza, M. Nee, E.K. Jones, I. Girard, D. Mach, A. Stasenko, I.P. Yamshchikov, Common Corpus: The largest collection of ethical data for LLM pre-training, in: International Conference on Learning Representations (ICLR 2026), 2026.

[18] T. Gebru, J. Morgenstern, B. Vecchione, J.W. Vaughan, H. Wallach, H. Daumé III, K. Crawford, Datasheets for datasets, Commun. ACM 64 (12) (2021) 86–92. https://doi.org/10.1145/3458723.

[19] E.M. Bender, B. Friedman, Data statements for natural language processing: Toward mitigating system bias and enabling better science, Trans. Assoc. Comput. Linguist. 6 (2018) 587–604. https://doi.org/10.1162/tacl_a_00041.

[20] M.D. Wilkinson, M. Dumontier, I.J. Aalbersberg, et al., The FAIR Guiding Principles for scientific data management and stewardship, Sci. Data 3 (2016) 160018. https://doi.org/10.1038/sdata.2016.18.

[21] P. Lewis, E. Perez, A. Piktus, et al., Retrieval-augmented generation for knowledge-intensive NLP tasks, in: H. Larochelle, M. Ranzato, R. Hadsell, M.F. Balcan, H. Lin (Eds.), Advances in Neural Information Processing Systems 33, Curran Associates, 2020, pp. 9459–9474.

[22] National Center for O\*NET Development, O\*NET Database, U.S. Department of Labor, Employment and Training Administration. https://www.onetcenter.org/database.html, 2026 (accessed 20 December 2026). **[OPEN: release number used]**

[23] J. Priem, H. Piwowar, R. Orr, OpenAlex: A fully-open index of scholarly works, authors, venues, institutions, and concepts, arXiv preprint (2022). https://doi.org/10.48550/arXiv.2205.01833.

[24] United States Code, Title 17, § 105, Subject matter of copyright: United States Government works. https://www.govinfo.gov/link/uscode/17/105, 2024 (accessed 23 December 2026).

[25] A.Z. Broder, On the resemblance and containment of documents, in: Proceedings. Compression and Complexity of SEQUENCES 1997, IEEE, 1997, pp. 21–29. https://doi.org/10.1109/SEQUEN.1997.666900.

[26] M. Koster, G. Illyes, H. Zeller, L. Sassman, Robots Exclusion Protocol, RFC 9309, RFC Editor, 2022. https://doi.org/10.17487/RFC9309.

[27] U.S. Nuclear Regulatory Commission, Generic Fundamentals Examinations for Reactor Operators. https://www.nrc.gov/licensing-applications/about-operator-licensing/history-of-rulemaking-activities-for-operator-licensing/generic-fundamentals-examinations-for-reactor-operators, 2026 (accessed 23 December 2026).

[28] S. Robertson, H. Zaragoza, The probabilistic relevance framework: BM25 and beyond, Found. Trends Inf. Retr. 3 (2009) 333–389. https://doi.org/10.1561/1500000019.

[29] F. Pedregosa, G. Varoquaux, A. Gramfort, et al., Scikit-learn: Machine learning in Python, J. Mach. Learn. Res. 12 (2011) 2825–2830.

[30] Qwen Team, Qwen3.5: Towards native multimodal agents. https://qwen.ai/blog?id=qwen3.5, 2026 (accessed 23 December 2026). Model cards: https://huggingface.co/Qwen/Qwen3.5-2B, https://huggingface.co/Qwen/Qwen3.5-4B, https://huggingface.co/Qwen/Qwen3.5-9B.

[31] W. Kwon, Z. Li, S. Zhuang, Y. Sheng, L. Zheng, C.H. Yu, J. Gonzalez, H. Zhang, I. Stoica, Efficient memory management for large language model serving with PagedAttention, in: Proceedings of the 29th Symposium on Operating Systems Principles (SOSP '23), ACM, New York, 2023, pp. 611–626. https://doi.org/10.1145/3600006.3613165.

[32] E.B. Wilson, Probable inference, the law of succession, and statistical inference, J. Am. Stat. Assoc. 22 (1927) 209–212. https://doi.org/10.1080/01621459.1927.10502953.

[33] Q. McNemar, Note on the sampling error of the difference between correlated proportions or percentages, Psychometrika 12 (1947) 153–157. https://doi.org/10.1007/BF02295996.

[34] U.S. Department of Energy, DOE Fundamentals Handbook: Mechanical Science, DOE-HDBK-1018/1-93 and DOE-HDBK-1018/2-93, Washington, DC, 1993. https://doi.org/10.2172/10154822.
