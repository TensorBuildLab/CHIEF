# Licence review of the Phase A federal group (2026-12-04)

Scope: the 2,055 documents of group `federal_a` that had no reuse statement inside the file and were therefore
tier B after collection. Rule code: `chief/collect/licence_rules.py`. Per-document result with the evidence text:
`data/chief/raw/federal_a/licence_review.jsonl`. Saved copies of the policy pages:
`data/chief/raw/federal_a/policy/`.

This is an evidence record made by the collection agent (an AI assistant) with a manual check of samples. It is
not a legal opinion and has not been seen by counsel or the university library. It should be before release.

## Basis
A work prepared by an officer or employee of the United States Government as part of official duties has no
copyright protection in the United States (17 U.S.C. 105(a), text read on govinfo.gov). For a federal document
without its own statement the open question is authorship, so the review asks of each document:
1. Is the publisher a federal agency?
2. Does the document name an outside author (contractor, grantee, national laboratory, university, consultant)?
3. Does the front matter carry a copyright notice or a copyright flag?
4. What does the publisher's own reuse policy say?

## Publisher policies read on 2026-12-04

| Publisher | Page | What it says | Used for |
|---|---|---|---|
| NIST | nist.gov/open/copyright-fair-use-and-licensing-statements-... | Works of NIST employees are not subject to copyright in the US; NIST may hold copyright in works by non-employees | NIST staff reports promoted; contractor reports and outside co-authors not |
| CDC/NIOSH | cdc.gov/other/agencymaterials.html | Most site information is public domain and may be freely reproduced; exceptions for contractor, grantee and third-party material | promoted |
| GSA | gsa.gov/website-information/website-policies | Most material is free of copyright; works by federal employees are public domain | promoted when no outside author is named |
| DOE | energy.gov/web-policies | Government information at DOE websites is in the public domain | DOE directives promoted; FEMP documents not (see below) |
| FEMA | fema.gov/about/website-information | Most material on FEMA.gov is free of copyright | promoted only when no contractor is named |
| NASA | nasa.gov/nasa-brand-center/images-and-media | NASA content is generally not subject to copyright in the US (page is about media) | NASA guide specifications promoted |
| EPA | epa.gov/web-policies-and-procedures/epa-disclaimers | Documents may be freely used for non-commercial, scientific and educational purposes; commercial use may be protected | **not promoted** |
| DoD, Army, Navy, Air Force, NIH | policy pages refuse the project crawler | not read | statute only |
| VA | web-policy pages read, no reuse statement found | | statute only |
| Federal Register | 1 CFR 2.6 | Anyone may reproduce Federal Register material without restriction | laws and regulations |

## Decision rule
- **Tier A, law:** statutes, executive orders, OMB circulars, regulation text.
- **Tier A, publisher policy / statute only:** federal agency publisher; no outside author named in the first
  12,000 characters or the last 8,000; no contract or grant number there; no copyright notice or copyright flag
  in the front matter. "Statute only" marks publishers whose policy page could not be read.
- **Tier B, contractor:** the document says it was prepared, written or authored by a named firm, council,
  university or laboratory, or cites a contract, grant or task-order number (interagency agreements excepted).
- **Tier B, outside affiliation:** NIST report whose title pages carry a university, company or guest/associate
  affiliation, or which is a collection of papers.
- **Tier B, series caution:** whole series kept back because the sample check found unattributed outside
  authorship likely: FEMP technical documents (written by national laboratories), DHS BIPS volumes, Air Force
  command design guides, VA research studies.
- **Tier B, copyright notice:** a copyright notice or flag in the front matter.
- **Excluded from the corpus:** publisher is not a federal agency. This removed 11 Green Seal standards and one
  Smithsonian document that WBDG hosts next to federal criteria. Ten non-English files were removed as well.

Pages with third-party copyright flags are dropped from every document as before, whatever its tier.

## Result

| Group | Documents | Tokens (M) | Tier A docs | Tier A tokens (M) | Tier B docs |
|---|---|---|---|---|---|
| NIST reports | 739 | 28.36 | 579 | 21.26 | 160 |
| DoD guide specifications | 389 | 7.70 | 389 | 7.70 | 0 |
| DoD criteria (UFC) | 141 | 5.41 | 141 | 5.41 | 0 |
| Other agencies on WBDG | 79 | 4.85 | 67 | 3.74 | 12 |
| Navy manuals | 75 | 3.64 | 67 | 2.98 | 8 |
| VA technical library | 134 | 2.40 | 112 | 1.26 | 22 |
| FEMA/DHS on WBDG | 29 | 2.37 | 7 | 0.45 | 22 |
| Laws, EPA, other (WBDG) | 36 | 1.96 | 24 | 0.73 | 12 |
| eCFR regulations | 50 | 1.85 | 50 | 1.85 | 0 |
| FEMP guides | 102 | 1.67 | 0 | 0.00 | 102 |
| FEMA library | 27 | 1.23 | 13 | 0.08 | 14 |
| GSA criteria on WBDG | 23 | 1.22 | 14 | 0.93 | 9 |
| Air Force and Air National Guard | 46 | 1.03 | 27 | 0.45 | 19 |
| USACE bulletins | 191 | 0.54 | 182 | 0.51 | 9 |
| NASA guide specifications | 50 | 0.51 | 50 | 0.51 | 0 |
| CDC/NIOSH | 107 | 0.42 | 107 | 0.42 | 0 |
| Defense Health Agency | 50 | 0.29 | 50 | 0.29 | 0 |
| GSA P100 and core standards | 2 | 0.23 | 2 | 0.23 | 0 |
| **Total** | **2,270** | **65.7** | **1,881** | **48.8** | **389** |

Before the review: 291 documents and 12.3 M tokens in tier A.

| Basis of the final tier | Documents | Tokens (M) |
|---|---|---|
| A: statement inside the document | 240 | 10.7 |
| A: law or regulation | 75 | 2.8 |
| A: federal authorship, publisher policy read | 757 | 22.6 |
| A: federal authorship, statute only | 817 | 13.5 |
| B: contractor or grantee named | 122 | 6.9 |
| B: outside affiliation (NIST) | 110 | 4.5 |
| B: series caution | 126 | 3.1 |
| B: copyright notice in front matter | 23 | 1.6 |

## How the rule was checked
- Three rounds: apply the rule, read front-matter samples of promoted and held-back documents per group, correct.
  Errors found and fixed on the way: NIST's own laboratories read as outside authors; "administration" matched
  as "NIST"; a sponsor's name shielding the contractor named after it ("prepared for GSA by LMI"); guest
  associates as NIST co-authors; body-text citations of national laboratories read as authorship.
- Final blind sample of 120 promoted documents: 45 had an organisation word in the first 6,000 characters; the 14
  read were all the agency's own units. No promoted document in the samples read named an outside author.
- The sample is small and the rule reads only the opening and closing pages.

## Known weak points
1. **Unattributed contractor work.** An agency manual written by a firm that is not named anywhere would pass.
   Most exposed: VA design manuals, Navy and Air Force guides, GSA guides. DoD and VA basis is statute only.
2. **Joint authorship in NIST reports** is caught only when an outside affiliation is printed on the title pages.
3. **Foreign rights.** 17 U.S.C. 105 applies in the United States; agencies state that foreign copyright may
   exist. A release should say so.
4. **Embedded third-party material** not flagged on its page (for example a table copied from a standard without
   a credit line) is not caught by this review.
5. **EPA documents stay in tier B** because EPA's own page limits free use to non-commercial purposes. This also
   applies to the EPA pages collected in v1.
6. The v1 `federal` group (108 tier B documents) has not been put through this review.
