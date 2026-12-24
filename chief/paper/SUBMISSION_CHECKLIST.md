# Before submission to Advanced Engineering Informatics

Status on 2026-12-24. The files in `submission/` pass every countable rule of the Guide for Authors
(`submission/CHECK_REPORT.txt`; rules and sources in `AEI_REQUIREMENTS.md`). The items below remain, in order of
weight. All are marked **[OPEN]** in the text.

## Decides whether the paper stands
1. **Review and rewrite by the authors.** The manuscript was drafted by an AI assistant from the project records.
   The journal's policy allows AI tools only "with human oversight and control" and requires authors to review,
   verify and adapt the text so that it is their own contribution. Read every section against the records, change
   what you would say differently, and only then confirm the declaration at the end of the manuscript.
2. **Human review of the knowledge base** (Section 5.5). Two reviewers, 240 documents, about 8 hours each.
   Workbooks: `data/chief/review/review_reviewer_A.xlsx`, `_B.xlsx`, `topics_checklist.xlsx`; protocol:
   `chief/review/REVIEW_PROTOCOL.md`; then `python chief/review/analyse_review.py` writes
   `chief/paper/review_results.json` and the open paragraph of Section 5.5 is replaced by the results.
3. **Data deposit** (required by the journal, research data Option C). Upload `data/chief/release/chief-k-v2.0/`
   to a repository that gives a DOI (Zenodo suggested, mirror on Hugging Face) and archive a release of the code.
   Enter the DOI in the data availability section, the cover letter and the datasheet.
4. **Licence review checked** by university counsel or the library (`collect/LICENCE_REVIEW_federal_a.md`) before
   the deposit, since the deposit redistributes text.

## Known weak points a reviewer will raise
5. **The measured benefit is small.** Retrieval from the knowledge base helped one of three models (+4.1 points);
   only one of fifteen comparisons survives a multiple-comparison correction. The paper says so. The journal asks
   for "noteworthy" evidence when an established method is applied to a new field, so a desk rejection is possible.
6. **The test questions are from nuclear plant operator licensing**, not building operation, and 39% of retrieved
   passages come from one handbook series written for that audience.
7. **The experiment protocol was changed twice** after pilots with cut-off answers. This is reported in Section 5.2.
8. A stronger paper would add: a dense or hybrid retriever, a filter on the `kind` field at retrieval time,
   a second model family, and a benchmark of human-written building-operation questions.

## To fill in
9. Authors, affiliations with postal address, corresponding author e-mail (title page and manuscript).
10. CRediT roles; funding statement in the journal's form; acknowledgements.
11. Declaration of competing interests: made with Elsevier's declarations tool, uploaded as .docx.
12. O*NET release number (reference 22).
13. Reference 28 (Robertson and Zaragoza): the Crossref record gives volume 4, issues 1-2, pages 1-174; the
    manuscript uses the commonly cited volume 3, pages 333-389. Check on the publisher's page.
14. Journal-name abbreviations against the List of Title Word Abbreviations (done from memory of the list).
15. Cover letter: date, signature, suggested reviewers if asked.

## Decisions
16. Books held because the first publisher signals no AI training (three BC trade books, two version 1 books).
17. Companion article in Data in Brief, which the guide encourages: `manuscript_data_descriptor.md` is a starting
    point.
18. Preprint on SSRN at submission (offered by the journal) or arXiv.

## Upload list (`chief/paper/submission/`)
manuscript.docx; title_page.docx; highlights.docx; Figure_1.pdf to Figure_4.pdf; graphical_abstract.tiff (or .pdf);
supplementary_material.docx; cover_letter.docx; the declarations-tool .docx (item 11).
