"""Parse the NRC Generic Fundamentals Examination question banks (BWR and PWR) into question records (component Q).

Source files (downloaded by the PI on 2026-12-04 from nrc.gov, because the site refuses the project crawler):
    data/chief/raw/open_b/files/nrc_gfe/{bwr,pwr}-bank.docx   parsed here
    data/chief/raw/open_b/files/nrc_gfe/{bwr,pwr}-bank.pdf    used for topic names and as a cross-check
The questions were written by NRC examiners for reactor-operator licence examinations. Nothing is generated or
rewritten: stem, options and answer key are the bank's text. Superscripts and subscripts are written as ^x and _x.

    python nrc_gfe.py   -> data/chief/qa/nrc_gfe.jsonl
"""
import collections
import json
import os
import re
import zipfile

ROOT = "/srv/data1/liangzhang/open-model-exploration/data/chief"
SRC = os.path.join(ROOT, "raw/open_b/files/nrc_gfe")
OUT = os.path.join(ROOT, "qa/nrc_gfe.jsonl")
SYM = {0x44: "Δ", 0xB0: "°", 0xB1: "±", 0xB3: "≥", 0xA3: "≤", 0xB4: "×", 0xB8: "÷", 0x6D: "μ", 0x70: "π", 0x71: "θ",
       0x72: "ρ", 0x68: "η", 0x57: "Ω", 0xBB: "≈", 0xB9: "≠", 0xAE: "→", 0xAD: "↑", 0xAF: "↓", 0x61: "α", 0x62: "β",
       0x67: "γ", 0x6C: "λ", 0x73: "σ", 0x74: "τ", 0x66: "φ", 0x53: "Σ", 0xD7: "×", 0xA5: "∞", 0xD6: "√", 0x2D: "-"}
TOKEN = re.compile(r"<w:t[^>]*>([^<]*)</w:t>|(<w:tab/>)|(<w:br/>)|(<w:noBreakHyphen/>)|(<w:sym [^>]*/>)")
# symbols in WordPerfect fonts, identified from their context in the PDF (93°F; quotation marks)
SYM_FONT = {("WP MathA", 0x45): "°", ("WP TypographicSymbols", 0x40): "\u201c", ("WP TypographicSymbols", 0x41): "\u201d"}
UNESC = {"&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": '"', "&apos;": "'"}
# topics an operator of building plant shares with a power-plant operator; the rest is reactor physics
BUILDING_TOPICS = re.compile(
    r"valve|sensor|detector|controller|positioner|pump|motor|generator|heat exchanger|condenser|demineraliz|"
    r"ion exchang|breaker|relay|disconnect|thermodynamic (units|process|cycle)|steam|fluid|heat transfer|"
    r"basic energy|properties", re.I)


def run_text(run):
    out = []
    va = re.search(r'<w:vertAlign w:val="(superscript|subscript)"', run)
    for t, tab, br, nbh, sym in TOKEN.findall(run):
        if t:
            for k, v in UNESC.items():
                t = t.replace(k, v)
            out.append(t)
        elif tab:
            out.append("\t")
        elif br:
            out.append("\n")
        elif nbh:
            out.append("-")
        elif sym:
            font = (re.search(r'w:font="([^"]+)"', sym) or [None, "Symbol"])[1]
            code = int(re.search(r'w:char="([0-9A-Fa-f]{4})"', sym).group(1), 16) & 0xFF
            out.append(SYM_FONT.get((font, code)) or (SYM.get(code) if font == "Symbol" else None) or f"[sym {font} {code:02X}]")
    s = "".join(out)
    if va and s.strip():
        s = ("^" if va.group(1) == "superscript" else "_") + s
    return s


def paragraphs(docx):
    x = zipfile.ZipFile(docx).read("word/document.xml").decode("utf8")
    body = x[x.index("<w:body"):]
    # mark table boundaries so that questions containing a table can be flagged
    for m in re.finditer(r"<w:p[ >].*?</w:p>|<w:tbl>|</w:tbl>", body, re.S):
        p = m.group(0)
        if p == "<w:tbl>":
            yield ("TBL", "", False)
        elif p == "</w:tbl>":
            yield ("/TBL", "", False)
        else:
            text = "".join(run_text(r) for r in re.findall(r"<w:r[ >].*?</w:r>", p, re.S))
            yield ("P", text, ("<w:drawing" in p or "<w:pict" in p or "<w:object" in p))


def topic_names(pdf):
    """Page header of the PDF: line 3 is the topic name; map it to the TOPIC codes printed on that page."""
    import pymupdf
    names = {}
    for page in pymupdf.open(pdf):
        lines = [l.strip() for l in page.get_text().splitlines() if l.strip()]
        if len(lines) < 4 or not lines[0].startswith("NRC Generic Fundamentals"):
            continue
        name = lines[2]
        for code in re.findall(r"TOPIC:\s*(\d{6})", page.get_text()):
            names.setdefault(code, collections.Counter())[name] += 1
    return {c: n.most_common(1)[0][0] for c, n in names.items()}


def parse(bank):
    names = topic_names(os.path.join(SRC, f"{bank}-bank.pdf"))
    recs, cur, in_tbl = [], None, 0
    for kind, text, fig in paragraphs(os.path.join(SRC, f"{bank}-bank.docx")):
        if kind == "TBL":
            in_tbl += 1
            continue
        if kind == "/TBL":
            in_tbl -= 1
            continue
        t = text.strip()
        m = re.match(r"TOPIC:?\s*(\d{6})", t)            # one heading in the BWR file lacks the colon
        if m:
            cur = dict(topic=m.group(1), k="", importance="", qid="", also="", lines=[], figure=False, table=False, answer="")
            recs.append(cur)
            continue
        if cur is None:
            continue
        cur["figure"] |= fig
        cur["table"] |= bool(in_tbl and t)
        m = re.match(r"(?:KNOWLEDGE:)?\s*(K\d+\.\d+)\s*(\[[^\]]*\])?\s*$", t)
        if m and not cur["qid"] and (t.startswith("KNOWLEDGE") or cur["k"]):     # a question may list several items
            cur["k"] = (cur["k"] + "; " if cur["k"] else "") + m.group(1)
            cur["importance"] = (cur["importance"] + "; " if cur["importance"] else "") + (m.group(2) or "").strip("[]")
            continue
        m = re.match(r"QID:\s*([BP]\d+)\s*(?:\(([BP]\d+)\))?", t)
        if m and not cur["qid"]:
            cur["qid"], cur["also"] = m.group(1), m.group(2) or ""
            continue
        m = re.match(r"ANSWER:\s*([A-D])\b", t)
        if m:
            if not cur["answer"]:
                cur["answer"] = m.group(1)
            continue
        if t and not cur["answer"]:
            cur["lines"].append((text.rstrip(), bool(in_tbl)))
    out = []
    for r in recs:
        opts, stem, key = {}, [], None
        for line, tbl in r["lines"]:
            m = re.match(r"\s*([A-D])\.(?:\s+(.*))?$", line, re.S)
            if m and (key is None and m.group(1) == "A" or key is not None and m.group(1) == chr(ord(key) + 1)):
                key = m.group(1)
                opts[key] = (m.group(2) or "").strip()
            elif key is None:
                stem.append(line.strip())
            else:                                           # continuation: table cells are joined with " | "
                opts[key] += ((" | " if tbl else "\n") if opts[key] else "") + line.strip()
        name = names.get(r["topic"], "")
        out.append(dict(
            id=f"nrc_gfe/{r['qid']}", bank=bank.upper(), qid=r["qid"], same_as=r["also"], topic_code=r["topic"],
            topic=name, knowledge=r["k"], importance=r["importance"], question="\n".join(stem).strip(),
            options={k: re.sub(r"[ \t]+", " ", v) for k, v in opts.items()}, answer=r["answer"],
            needs_figure=r["figure"], has_table=r["table"],
            complete=bool(r["qid"] and r["answer"] and len(opts) == 4 and stem),
            building_relevant=bool(BUILDING_TOPICS.search(name))))
    return out


def main():
    allq = parse("bwr") + parse("pwr")
    seen, out = {}, []
    for q in allq:                                   # a question shared by both banks is kept once
        if q["same_as"] and q["same_as"] in seen:
            seen[q["same_as"]]["also_in"] = q["qid"]
            continue
        seen[q["qid"]] = q
        out.append(q)
    ev = ("NRC Generic Fundamentals Examination question bank ({bank}), published by the U.S. Nuclear Regulatory "
          "Commission. NRC site disclaimer (https://www.nrc.gov/about-nrc/site-disclaimer, read 2026-12-04): \"NRC's "
          "website constitutes a U.S. Government Work under federal copyright law and as such, it is not subject to "
          "copyright. It is freely available ... for any purpose, in any form, and there are no restrictions on use.\" "
          "NRC asks for the courtesy of credit; copyrighted third-party material is excepted. 17 U.S.C. 105.")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        for q in out:
            q.update(source=f"NRC GFE question bank, {q['bank']}", publisher="U.S. Nuclear Regulatory Commission",
                     url="https://www.nrc.gov/licensing-applications/about-operator-licensing/history-of-rulemaking-activities-for-operator-licensing/generic-fundamentals-examinations-for-reactor-operators",
                     license="PD-USGov", tier="A", license_evidence=ev.format(bank=q["bank"]),
                     written_by="human (NRC examiners)", authority="G1")
            f.write(json.dumps(q, ensure_ascii=False) + "\n")
    c = collections.Counter()
    for q in out:
        c["total"] += 1
        c["complete"] += q["complete"]
        c["figure"] += q["needs_figure"]
        c["table"] += q["has_table"]
        c["building"] += q["building_relevant"]
        c["building_text_only"] += q["building_relevant"] and q["complete"] and not q["needs_figure"]
    print(f"parsed BWR+PWR {len(allq)}; unique {c['total']}; complete {c['complete']}; with figure {c['figure']}; "
          f"with table {c['table']}; building-relevant topics {c['building']}; of those complete and text-only "
          f"{c['building_text_only']} -> {OUT}")
    t = collections.Counter((q["topic"], q["building_relevant"]) for q in out)
    for (name, rel), n in sorted(t.items(), key=lambda kv: -kv[1]):
        print(f"  {n:5d}  {'keep ' if rel else 'other'}  {name}")


if __name__ == "__main__":
    main()
