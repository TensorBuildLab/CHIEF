# federal collection report (2026-11-11)

Collector `chief/collect/federal.py` (generic UA, >=1.2 s/host, robots.txt, no TLS bypass; `--only`, `--no-download`).
Output data/chief/text/federal.jsonl: **201 records, 30.0 M chars (~7.5 M tokens)**; tier A 93, tier B 108.
Manifest + failure log in data/chief/raw/federal/ (manifest.jsonl, status.jsonl).

Collected: 20 Army TM 5-6xx, 27 current UFC, 14 inactive O&M UFC, 8 UFM (2026 O&M series), 9 NAVFAC MO manuals
(incl. MO-209, MO-322 vol 1-2), 15 DOE Fundamentals Handbooks, 7 NASA guides, 3 NIST APAR/VPACC, 6 eCFR texts
(OSHA 1910.134/.146/.147/.1200/Subpart S, 40 CFR 82 Subpart F), EPA BAQ/asbestos guides, ENERGY STAR BUM + Portfolio
Manager references, CDC Legionella toolkit, 74 EPA web pages (IAQ Tools for Schools, Section 608), 7 contractor
documents (FEMP O&M guide, AMO sourcebooks; tier B "unspecified-USG-funded").

Tier rule: A only when the document itself states public release / not subject to copyright (quote stored), plus
eCFR. Federal works without such a statement (NASA, NIST, ENERGY STAR, CDC, EPA web) are tier B "PD-USGov-unverified":
TODO promote with agency-level policy evidence (e.g. EPA "public domain unless otherwise noted") after review.

Fixes on 2026-11-11: EPA HTML extraction (77/80 pages empty -> trafilatura fallback); OCR for scanned PDFs
(RapidOCR; TM 5-650, UFC 3-410-05N, NISTIR 7036); NAVFAC links pointed at the www.wbdg.org JS shell -> legacy.wbdg.org,
and downloads now reject non-PDF content.

Copyright filter: 75+ pages dropped (FEMP guide 28, TMs 26), listed per record in notes. Tables copied from
standards without an attribution line are not caught (e.g. NFPA 70E-style PPE tables in UFM 3-560-01): TODO
second scan for ASHRAE/NFPA/NEC attributions.
Not found: Army TM 5-683/684/685/691/811-1/813-1, UFC 3-401-01 (broken link). Not collected: EPA I-BEAM (archive
offline; UNT robots.txt blocks AI crawlers), PNNL Re-tuning (NC clause).
