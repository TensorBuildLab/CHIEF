"""Shared helpers for CHIEF corpus collectors.

Layout (raw data is never committed to git):
    data/chief/raw/<group>/files/...         downloaded originals (PDF, HTML, XML, ...)
    data/chief/raw/<group>/manifest.jsonl    one record per document (see Record)
    data/chief/text/<group>.jsonl            extracted text, one record per document (same id)

Every record keeps provenance and licence, so any subset can be rebuilt or filtered later.
"""
from __future__ import annotations

import dataclasses
import hashlib
import json
import os
import time
from typing import Optional

import requests

ROOT = "/srv/data1/liangzhang/open-model-exploration/data/chief"
UA = "CHIEF-corpus-research-crawler/0.1 (academic research; building-operations corpus)"
TIERS = ("A", "A-SA", "B", "C")
TAXONOMY = {
    "T1": "building systems", "T2": "controls & BAS", "T3": "daily operations & rounds",
    "T4": "maintenance management", "T5": "troubleshooting & FDD", "T6": "IEQ & comfort",
    "T7": "energy management, utility analysis & M&V", "T8": "safety & compliance",
    "T9": "emergency & resilience", "T10": "commissioning & retro-commissioning",
    "T11": "planning, budgeting & capital renewal", "T12": "people, communication & tenant relations",
    "T13": "sustainability & decarbonisation", "T14": "data & digital tools",
}


@dataclasses.dataclass
class Record:
    id: str                       # stable: <group>/<slug>
    group: str                    # collector name, e.g. federal, papers, swdocs, oer, wiki, stackexchange
    title: str
    url: str                      # where it was fetched
    publisher: str
    license: str                  # SPDX-like: PD-USGov, CC0-1.0, CC-BY-4.0, CC-BY-SA-4.0, BSD-3-Clause, ...
    tier: str                     # A, A-SA, B, C (see chief/SOURCES.md)
    license_evidence: str         # quote or pointer proving the licence
    path: str = ""                # local file, relative to ROOT
    sha256: str = ""
    bytes: int = 0
    fmt: str = ""                 # pdf, html, xml, md, tex, txt, json
    date: str = ""                # publication / version date if known
    fetched: str = ""             # ISO time of download
    topics: list = dataclasses.field(default_factory=list)   # free tags
    taxonomy: list = dataclasses.field(default_factory=list) # T1-T14 guesses (refined later)
    notes: str = ""

    def check(self):
        assert self.tier in TIERS, self.tier
        assert self.license and self.license_evidence, self.id


class Fetcher:
    """Polite HTTP: generic research User-Agent, retries with backoff, per-host minimum delay."""

    def __init__(self, delay=1.0, timeout=60):
        self.s = requests.Session()
        self.s.headers["User-Agent"] = UA
        self.delay, self.timeout, self.last = delay, timeout, {}

    def get(self, url, stream=False, tries=4, **kw):
        host = url.split("/")[2] if "://" in url else url
        for k in range(tries):
            wait = self.delay - (time.time() - self.last.get(host, 0))
            if wait > 0:
                time.sleep(wait)
            self.last[host] = time.time()
            try:
                r = self.s.get(url, timeout=self.timeout, stream=stream, **kw)
                if r.status_code in (429, 500, 502, 503, 504):
                    raise requests.HTTPError(str(r.status_code))
                return r
            except (requests.RequestException,) as e:
                if k == tries - 1:
                    raise
                time.sleep(2 ** k * 2)

    def download(self, url, dest, **kw) -> Optional[dict]:
        """Download to dest (skips if present). Returns {sha256, bytes} or None on HTTP error."""
        if os.path.exists(dest) and os.path.getsize(dest) > 0:
            return dict(sha256=sha256_file(dest), bytes=os.path.getsize(dest))
        r = self.get(url, stream=True, **kw)
        if r.status_code != 200:
            return None
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        h, n = hashlib.sha256(), 0
        tmp = dest + ".part"
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk); h.update(chunk); n += len(chunk)
        os.replace(tmp, dest)
        return dict(sha256=h.hexdigest(), bytes=n)


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class Manifest:
    """Append-only JSONL manifest keyed by record id (re-runs skip existing ids)."""

    def __init__(self, group):
        self.dir = os.path.join(ROOT, "raw", group)
        os.makedirs(os.path.join(self.dir, "files"), exist_ok=True)
        self.path = os.path.join(self.dir, "manifest.jsonl")
        self.ids = set()
        if os.path.exists(self.path):
            for line in open(self.path):
                self.ids.add(json.loads(line)["id"])

    def has(self, rid):
        return rid in self.ids

    def add(self, rec: Record):
        rec.check()
        if rec.id in self.ids:
            return
        if not rec.fetched:
            rec.fetched = time.strftime("%Y-%m-%dT%H:%M:%S")
        with open(self.path, "a") as f:
            f.write(json.dumps(dataclasses.asdict(rec), ensure_ascii=False) + "\n")
        self.ids.add(rec.id)


def write_text(group, records):
    """records: iterable of dicts {id, text, ...}; writes data/chief/text/<group>.jsonl."""
    os.makedirs(os.path.join(ROOT, "text"), exist_ok=True)
    with open(os.path.join(ROOT, "text", f"{group}.jsonl"), "w") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
