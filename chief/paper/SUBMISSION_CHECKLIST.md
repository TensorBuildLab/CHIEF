# Before this manuscript can be submitted

`manuscript.md` is complete as a description of what was done. It is not ready to submit. The items below are
marked **[OPEN]** in the text; the first three decide whether the paper stands.

## Needed for the paper to stand
1. **Human review (Technical Validation).** A stratified random sample of records read by two people, at least
   one a practitioner: on topic, cleanly extracted, free of third-party material. Suggested: 30 records per
   source family (8 families, 240 records), with agreement reported. Same reviewers check the 148-topic
   checklist. A sampling script can be written from `data/chief/v2/manifest.jsonl`.
2. **Licence review checked** by university counsel or the library (`collect/LICENCE_REVIEW_federal_a.md`),
   and the same rule run on the 3,005 version 1 records that were never reviewed.
3. **Data deposit.** Where the open tiers go (Zenodo or Hugging Face), the DOI, and the register for tier B.
   A data journal will not review without it.

## Decisions for the PI
4. Books held because the first publisher signals no AI training: three BC trade books (LibreTexts copies) and,
   for consistency, two version 1 books (Basic HVAC; Sim Labs for Thermodynamics, origin to be confirmed).
5. Research papers and community text of version 1: this draft leaves them out of CHIEF-K entirely.
6. Risk sources: Navy training courses, Reclamation FIST manuals, EPA WaterSense.
7. Permission letters for the national-laboratory guides (the 26 thin topics depend on them).
8. Target journal. The draft follows the Scientific Data descriptor structure; the abstract is over that
   journal's 170-word limit and would need trimming.

## To fill in
9. Authors, affiliations, funding, contributions, competing interests.
10. Citation for the building-operations job-task analysis. Could not be opened by the reference check; lead:
    Job Task Analysis: Building Operations Professional, NREL/SR-7A40-62330, 2015, hosted by NIBS as AT03c.
    Read the PDF before citing.
11. O*NET release number used for the eight occupations (reference 21).
12. Reference 24 (Broder 1997): conference year confirmed, print year not.

## Would strengthen it
13. A small utility experiment: a retrieval or fine-tuning test showing the corpus helps on human-written
    questions (the 1,279 complete NRC building-plant questions and 1,160 Kuphaldt questions are candidates).
14. Extract figures for the questions that need them; split the 96 solved problems in Cleynen.
15. Measure the off-topic share (part of item 1) and decide on a relevance threshold.
16. Exact token counts with a named tokenizer in place of characters / 4.

## Correction to the earlier outline
`OUTLINE.md` says a review found "63/66 prior studies research-only data". The review (reference 8) classes 63
of 66 studies as research-only in deployment readiness. It says nothing about their data. The manuscript uses
the correct statement.
