# Advanced Engineering Informatics: requirements and status

Source: the journal's Guide for Authors as saved by the PI on 2026-12-23 (17 pages, ScienceDirect), read in full.
The saved copy is in `data/chief/aei_guide/` (not in git). Each line below is a rule from that guide, the file
that meets it, and the status. "PI" marks what only the authors can do.

## Scope (decides whether the paper is sent to review)
| Guide | How the paper answers | Status |
|---|---|---|
| Emphasis on both "knowledge" and "engineering applications"; "the science of supporting knowledge-intensive activities" | The paper is framed as knowledge acquisition for a knowledge-intensive engineering task (operating building plant): explicit representation of provenance, licence and authority per knowledge record, and use of that knowledge by retrieval | written (sections 1, 3) |
| "Validate the generality, power and scalability of new methods through vigorous evaluation, preferably both qualitatively and quantitatively" | Quantitative: coverage audit of 148 topics; retrieval experiment with three models, four conditions, paired tests. Qualitative: reading of samples, failure analysis. Human review of a sample | experiment done, effect small (see SUBMISSION_CHECKLIST.md item 5); **human review open (PI)** |
| "Papers missing explicit representation and use of knowledge ... do not normally qualify" | The record schema and its use in retrieval are the subject; no soft-computing or optimisation contribution is claimed | written |
| "Application of an established method to a new engineering subdomain will qualify only if they convincingly demonstrate noteworthy new power, generality or scalability" | Retrieval itself is established and is not claimed as new. The claim is the knowledge base and its construction method. **Risk of desk rejection remains; see cover letter** | risk stated |
| Software-engineering-only papers are out of scope | The crawler engineering is in the supplement, not the argument | written |
| Article types: original research papers and reviews | Original research paper | ok |

## Files to upload
| Guide | File in `chief/paper/submission/` | Status |
|---|---|---|
| Manuscript in editable .docx, single column, no strikethrough or underline | `manuscript.docx` | built |
| Title page: title, author names, affiliations with lowercase superscript letters and full postal address with country, corresponding author with e-mail | `title_page.docx` | **PI: names, addresses, e-mail** |
| Abstract: at most 250 words, stands alone, no references, no uncommon abbreviations | in manuscript; counted by the build script | checked at build |
| Keywords: 1 to 7, English, no keywords joined with "and" or "of" | in manuscript | checked at build |
| Highlights (encouraged): separate editable file with "highlights" in the name; 3 to 5 bullets, each at most 85 characters with spaces | `highlights.docx` | checked at build |
| Graphical abstract (encouraged): separate file, at least 1328 pixels wide, longest side horizontal, readable at 13 cm; TIFF, EPS, PDF or MS Office | `graphical_abstract.pdf` and `.tiff` | built |
| Figures as separate files named Figure_1, Figure_2 ...; vector drawings as EPS or PDF with fonts embedded; one graph per file; cited in the text; captions; accessible colours | `Figure_1.pdf` ... | built |
| Tables as editable text, numbered in order, captions, notes below, no vertical rules or shading | in manuscript | built |
| Declaration of competing interests, made with Elsevier's declarations tool and uploaded as .docx | not a file this project can make | **PI: run the tool** |
| Supplementary material: cited in the text, with a caption per file | `supplementary_material.docx` | built |
| Research data, Option C (required): deposit in a repository and give the link at submission, or state why not | deposit package in `data/chief/release/`; data statement in manuscript | **PI: deposit and DOI** |
| Cover letter | the guide does not ask for one; `cover_letter.docx` is prepared because the submission system offers the field | **PI: sign** |

## Inside the manuscript
| Guide | Status |
|---|---|
| Numbered sections (1, 1.1, 1.1.1); abstract not numbered; cross-references by number | done |
| Acknowledgements in their own section directly before the reference list, not on the title page | section present; **PI: text** |
| Funding statement in the guide's form, or the fixed sentence for no funding | **PI: grant numbers** |
| Author contributions with CRediT roles | **PI: assign roles**; draft roles given |
| "Declaration of generative AI and AI-assisted technologies in the manuscript preparation process", new section before the references | drafted truthfully; **PI must review, edit and take responsibility as the policy requires** |
| References: numbers in square brackets in order of first citation; journal names abbreviated by LTWA; DOIs; preprints marked; published version used where it exists; web references with access date; datasets marked [dataset] | done; abbreviations to be checked by the PI against LTWA |
| Every reference is a real source | all checked against primary pages on 2026-12-20 except as listed in SUBMISSION_CHECKLIST.md |
| American or British English, not mixed | British throughout |
| Inclusive language; no maps; no image manipulation | not applicable or met |
| AI and figures: data plots may be made with AI tools when derived directly from the data by reproducible methods | figures are drawn by `make_figures.py` from the data files |

## Policies the PI must be aware of
- **Generative AI.** The guide allows AI tools "with human oversight and control" and "never ... as a substitute for
  human critical thinking, expertise, and evaluation". Authors must review and verify all AI output, edit and adapt
  it so the manuscript "represents the author's authentic and original contribution", and must not list an AI tool
  as an author. This manuscript was drafted by an AI assistant from the project records. The declaration says so.
  Submitting it requires that the authors read, check and rewrite it as their own. That step cannot be delegated.
- **Submission declaration.** Not published or under consideration elsewhere; approved by all authors.
- **Authorship.** Three criteria (contribution, drafting or critical revision, final approval). No authorship
  changes after submission without the editor; none after acceptance.
- **Preprint.** Allowed; an SSRN posting can be chosen at submission.
- **Co-submission.** The guide encourages a companion article in Data in Brief describing the data. The earlier
  data-descriptor draft (`manuscript_data_descriptor.md`) is close to what that would need.
- **Peer review** is single anonymized, so author names stay in the manuscript.
