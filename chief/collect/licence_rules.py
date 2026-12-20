"""Licence review rules for US federal documents that carry no reuse statement of their own.

A US federal work (prepared by an officer or employee of the United States Government as part of that person's
official duties) has no copyright protection in the United States: 17 U.S.C. 105(a). The question for a document
without its own statement is therefore authorship, not permission. `review()` answers it conservatively from what
the document and its publisher say:

  A / PD-USGov-law        statutes, executive orders, OMB circulars, regulations: edicts of government
  A / PD-USGov            issued by a federal agency as its own criteria or guidance, no contractor, grantee or
                          third-party attribution in the front matter, no copyright notice in the front matter;
                          the publisher's reuse policy is quoted where a policy page could be read
  B / unspecified-USG-funded   front matter names a contractor, grantee, laboratory or other outside author
  B / PD-USGov-unverified      copyright notice in the front matter, or publisher policy does not allow the inference
  C / excluded            publisher is not a federal agency (private standards body, trust instrumentality)

The review reads only the front matter (first FRONT characters of the extracted text plus the list of pages that
were dropped for copyright flags). It was written and applied on 2026-12-04 by the collection agent; it is an
evidence record, not a legal opinion, and has not been checked by counsel.
"""
from __future__ import annotations

import re

FRONT = 12000
STATUTE = ("17 U.S.C. 105(a): \"Copyright protection under this title is not available for any work of the United "
           "States Government\" (govinfo.gov, USCODE-2024-title17-chap1-sec105, read 2026-12-04)")

# publisher/source pattern -> (name, policy URL or "", quoted policy sentence or "", note)
PUBLISHERS = [
    (r"\bnist\b|national institute of standards|national bureau of standards",
     "NIST", "https://www.nist.gov/open/copyright-fair-use-and-licensing-statements-srd-data-software-and-technical-series-publications",
     "Pursuant to title 17 United States Code Section 105, works of NIST employees are not subject to copyright "
     "protection in the United States.", "NIST contractor reports (GCR) are not covered"),
    (r"centers for disease control|niosh|cdc", "CDC/NIOSH", "https://www.cdc.gov/other/agencymaterials.html",
     "Most of the information on the CDC and ATSDR websites is not subject to copyright, is in the public domain, "
     "and may be freely used or reproduced without obtaining copyright permission.",
     "exceptions: contractor, grantee and third-party material; attribution to CDC requested"),
    (r"general services administration|\bgsa\b", "GSA", "https://www.gsa.gov/website-information/website-policies",
     "Works produced by federal government employees in the course of their employment are generally not protected "
     "by copyright and are in the public domain in the U.S.", ""),
    (r"department of energy|\bdoe\b|federal energy management", "DOE", "https://www.energy.gov/web-policies",
     "Government information at DOE websites is in the public domain.",
     "national-laboratory and contractor documents are not government information in this sense"),
    (r"department of defense|\bdod\b|navy|navfac|army|usace|air force|afcec|air national guard|defense health",
     "DoD and military departments", "", "", "DoD policy pages refuse the project crawler; basis is the statute"),
    (r"veterans affairs", "VA", "", "", "no reuse statement found on VA policy pages; basis is the statute"),
    (r"aeronautics and space|nasa", "NASA", "https://www.nasa.gov/nasa-brand-center/images-and-media/",
     "NASA content ... generally are not subject to copyright in the United States.",
     "the page is about media; guide specifications are NASA-edited sections of the DoD UFGS"),
    (r"emergency management|homeland security|fema|cisa", "DHS/FEMA", "https://www.fema.gov/about/website-information",
     "Most material on FEMA.gov is free of copyright and may be copied and distributed without permission.",
     "FEMA guides are often prepared by contractors (e.g. Applied Technology Council): checked per document"),
    (r"national institutes of health", "NIH", "", "", "policy page refuses the project crawler; basis is the statute"),
]
NOT_FEDERAL = re.compile(r"green seal|smithsonian|national institute of building sciences", re.I)
LAW = re.compile(r"federal and executive government|access board", re.I)
EPA = re.compile(r"environmental protection agency", re.I)
EPA_NOTE = ("EPA disclaimers page (read 2026-12-04): documents \"may be freely distributed and used for "
            "non-commercial, scientific and educational purposes\"; commercial use may be protected. No promotion "
            "on publisher policy.")

# organisation words are matched case-sensitively so that "prepared by the district team" is not an attribution
# series where the sample check found unattributed outside authorship to be likely; kept in tier B as a group
SERIES_STAY_B = [
    (r"^femp", "FEMP technical documents are normally written by national laboratories under contract; this one "
               "does not state its authorship."),
    (r"\bBIPS[ -]?\d", "DHS Building and Infrastructure Protection Series volumes were prepared under contract."),
    (r"airforce_design_guides", "Air Force command design guides: authorship is not stated and architect-engineer "
                                "firms commonly prepared them."),
    (r"VA study:", "VA research studies (e.g. VA Hospital Building System) were prepared by outside consultants."),
]

ORG = (r"(Inc\b|INC\b|Incorporated|LLC|L\.L\.C|Corp\b|Corporation|CORPORATION|Associates|ASSOCIATES|Council|COUNCIL|"
       r"Universit|UNIVERSIT|College|Institute|INSTITUTE|Laborator|LABORATOR|Consult|CONSULT|Engineers\b|ENGINEERS|"
       r"Architects\b|ARCHITECTS|Group\b|GROUP|Company|COMPANY|Partners|\bLMI\b|\bSAIC\b|\bURS\b|\bHOK\b|Battelle|"
       r"Booz|Foundation|Society|Association|Ltd\b|GmbH)")
CONTRACTOR_PREPARED = re.compile(
    r"(?i:prepared\s+for\s+[^\n]{0,80}?\s+by|prepared\s+by|written\s+by|authored\s+by)\s*:?\s*"
    r"(?P<who>[^.\n]{0,120}?" + ORG + r")")
CONTRACT_REF = re.compile(
    r"under\s+(sub)?contract\s+(no|number|#|to|with)|contract\s+(no|number|#)\s*[.:]?\s*[A-Z]{1,6}[- ]?[A-Z0-9]|"
    r"(cooperative agreement|grant)\s+(no|number|#)|under\s+grant|subcontract(or)?\s+to|"
    r"task order\s+(no|number)|\bGCR\s+\d", re.I)
# national laboratories and frequent agency contractors, searched in the title and closing pages
KNOWN_OUTSIDE = re.compile(
    r"Pacific Northwest National Laboratory|\bPNNL-\d|National Renewable Energy Laboratory|NREL/|DOE/GO-\d|"
    r"Lawrence Berkeley|\bLBNL-|Oak Ridge National Laboratory|ORNL/|Alliance for Sustainable Energy|"
    r"Contract (No\.? )?DE-AC\d\d|Applied Technology Council|National Institute of Building Sciences|"
    r"Building Seismic Safety Council|American Society of Civil Engineers|Booz Allen")
# an outside affiliation on the title pages of a report series that mixes staff and guest authors
OUTSIDE_AFFIL = re.compile(r"PREP Associate|Guest Researcher|Research Associate|University|College\b|Inc\.|Incorporated|Corp\.|Corporation|LLC|Company|GmbH|Ltd\.|"
                           r"Institute of Technology|Polytechnic|Universit[éä]")
TAIL = 8000
INTERAGENCY = re.compile(r"interagency agreement|DE-A[I1]\d|\bIAG\b", re.I)
GOV_ORG = re.compile(r"building and fire research laboratory|engineering laboratory|information technology laboratory|"
                     r"center for (building technology|fire research)|office of applied economics|"
                     r"national (bureau|institute) of standards|department of|u\.?s\.? (army|navy|air force)|"
                     r"naval facilities|corps of engineers|veterans affairs|general services|"
                     r"centers for disease|niosh|federal emergency|\bnasa\b|air force civil engineer", re.I)
COPYRIGHT = re.compile(r"(©\s*(19|20)\d\d|\(c\)\s*(19|20)\d\d|copyright\s*(©|\(c\))?\s*(19|20)\d\d|"
                       r"all rights reserved)[^\n]{0,80}", re.I)
SPEC_TEMPLATE = re.compile(r"ufgs|master_specifications|guide spec", re.I)   # templates full of "Contract No." blanks


def _snip(m, text):
    return re.sub(r"\s+", " ", text[max(0, m.start() - 40): m.end() + 80]).strip()[:220]


def review(source, publisher, title, text, dropped_copyright, declared_contractor=False):
    """-> (tier, licence, evidence, basis). dropped_copyright: list of (page, snippet)."""
    who = f"{publisher} {source}"
    if NOT_FEDERAL.search(publisher):
        return ("C", "copyright-third-party", f"Publisher '{publisher}' is not a US federal agency.", "not federal")
    if LAW.search(publisher) or re.match(r"(EO|Executive Order|Public Law|OMB)\b", title):
        return ("A", "PD-USGov", "Statute, executive order, circular or regulation: edict of government; "
                + STATUTE, "law")
    front = text[:FRONT]
    for rx, why in SERIES_STAY_B:
        if re.search(rx, source + " " + title, re.I):
            return ("B", "PD-USGov-unverified", why, "series caution")
    if declared_contractor:
        return ("B", "unspecified-USG-funded", "Catalogued as a contractor or grantee report.", "contractor")
    template = bool(SPEC_TEMPLATE.search(source))
    is_nist = bool(re.match(r"nist", source))
    if is_nist and re.search(r"selected papers|proceedings|symposium|conference", title, re.I):
        return ("B", "PD-USGov-unverified", "Collection of papers: authors outside NIST are likely.", "outside affiliation")
    # acknowledgements often sit at the end; NIST reports end in reference lists, so only their front is read
    ends = front if (template or is_nist) else front + "\n" + text[-TAIL:]
    for m in CONTRACTOR_PREPARED.finditer(ends):
        eol = ends.find("\n", m.end())
        eol = m.end() + 80 if eol < 0 else min(eol, m.end() + 80)
        if not GOV_ORG.search(ends[m.start("who"): eol]):               # the named author (to end of line), not the sponsor
            return ("B", "unspecified-USG-funded",
                    f"Document attributes authorship outside the agency: \"{_snip(m, ends)}\"", "contractor")
    if not template:
        m = CONTRACT_REF.search(ends)
        if m and not INTERAGENCY.search(ends[max(0, m.start() - 200): m.end() + 200]):
            return ("B", "unspecified-USG-funded", f"Document refers to a contract or grant: \"{_snip(m, ends)}\"",
                    "contractor")
        m = KNOWN_OUTSIDE.search(ends)          # title pages and closing pages only: citations in the body do not count
        if m and not re.search(r"\bnist\b|national institute of standards", who, re.I):
            return ("B", "unspecified-USG-funded",
                    f"Title or closing pages name a national laboratory or contractor: \"{_snip(m, ends)}\"", "contractor")
        if re.search(r"^nist|femp", source):
            m = OUTSIDE_AFFIL.search(text[:3000])
            if m:
                return ("B", "unspecified-USG-funded",
                        f"Outside affiliation on the title pages: \"{_snip(m, text[:3000])}\"", "outside affiliation")
    m = COPYRIGHT.search(front)
    if m and not GOV_ORG.search(m.group(0)):
        return ("B", "PD-USGov-unverified", f"Copyright notice in the front matter: \"{_snip(m, front)}\"", "copyright notice")
    early = [(p, s) for p, s in (dropped_copyright or []) if p <= 6]
    if early:
        return ("B", "PD-USGov-unverified", f"Copyright flag on front-matter page {early[0][0]}: \"{early[0][1][:160]}\"",
                "copyright notice")
    if EPA.search(publisher):
        return ("B", "PD-USGov-unverified", EPA_NOTE, "publisher policy")
    for rx, name, url, quote, note in PUBLISHERS:
        if re.search(rx, who, re.I):
            ev = f"{name} publication with no outside authorship or copyright notice in its front matter. " + STATUTE
            if url:
                ev += f". Publisher policy ({url}, read 2026-12-04): \"{quote}\""
            if note:
                ev += f" [{note}]"
            return ("A", "PD-USGov", ev, "publisher policy" if url else "statute only")
    return ("B", "PD-USGov-unverified", "Publisher not in the reviewed list.", "unreviewed publisher")
