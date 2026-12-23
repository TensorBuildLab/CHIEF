# Review protocol for CHIEF-K (technical validation)

Purpose: estimate, with people and not with a model, how much of the corpus is on topic, cleanly extracted, free
of third-party material and written by people. The result goes into the Technical Validation section of the paper.

Who: two reviewers working independently, at least one with building-operations or facility-engineering practice.
Reviewers do not discuss records before both sheets are complete, and do not use an AI assistant to fill them in.

What you get: `review_reviewer_A.xlsx` or `review_reviewer_B.xlsx`. Each row is one document drawn at random
(the same number from each of eight source families, 240 in all), with an excerpt of about 1,500 characters
taken from a random place in the document. Open the address when the excerpt is not enough to judge.

Fill four columns for every row.

1. on_topic. Would a building operator, maintenance technician, energy manager, commissioning provider or
   facility manager use this knowledge in the job?
   2 = yes, the excerpt is about operating, maintaining, troubleshooting, commissioning or managing building
   systems, or the physics, safety rules or tools needed for that;
   1 = partly: related engineering (design criteria, construction specification, general physics) that an operator
   would rarely need;
   0 = no: another subject (for example furniture, airfield pavements, reactor physics).
2. extraction. Is the text usable as it stands?
   2 = clean; 1 = minor faults (a broken table, stray header or footer, a few garbled characters);
   0 = unusable (scrambled columns, mostly numbers or fragments, wrong language).
3. third_party_material. Does the excerpt, or the document front matter when you open it, show material that
   belongs to someone other than the stated publisher: a copyright line of a company or society, a table or figure
   credited to a standard, a manufacturer's manual, a reprinted article? y / n / unsure.
4. reads_as_human_written. Any sign that the text was produced by a language model (stated in the document, or
   obvious from the text)? Answer y when it reads as written by people, n when you see such a sign, unsure
   otherwise.

Use the notes column for anything that would change a screening rule.

A practitioner also fills `topics_checklist.xlsx`: for each of the 148 topics, does it belong in an operator's
knowledge, is the name right, and which topics are missing.

When both sheets are done, run `analyse_review.py`. It reports, for the corpus and per source family, the share of
records in each category with 95% intervals, weights the family results by family size, and gives the agreement
between the two reviewers (percentage and Cohen's kappa). Disagreements are then discussed and the agreed value is
recorded in a third sheet; the paper reports both the independent and the agreed figures.

Expected time: about 2 minutes per row, 8 hours per reviewer.
