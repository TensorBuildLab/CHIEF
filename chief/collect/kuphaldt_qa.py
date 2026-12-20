"""Parse Tony R. Kuphaldt's Socratic Electronics worksheets into question/answer records (component Q).

Source: https://www.ibiblio.org/kuphaldt/socratic/selec.tar.gz (CC BY 3.0 US on the index page; each question file
carries "released under the Creative Commons Attribution License"). Every src/NNNNN.tex holds one question with
the author's answer and teaching notes; src/*.seq lists the questions of each worksheet.

Nothing is generated or rewritten: the text is the author's, with TeX layout commands removed. Questions whose
question or answer refers to a figure are kept but flagged, because the figure is not in the text.

    python kuphaldt_qa.py      -> data/chief/qa/kuphaldt_socratic.jsonl
"""
import collections
import json
import os
import re

ROOT = "/srv/data1/liangzhang/open-model-exploration/data/chief"
SRC = os.path.join(ROOT, "raw/open_b/files/kuphaldt_socratic/src/selec/src")
OUT = os.path.join(ROOT, "qa/kuphaldt_socratic.jsonl")
BLOCK = {k: re.compile(r"%\(BEGIN_" + k + r"\)(.*?)%\(END_" + k + r"\)", re.S) for k in ("QUESTION", "ANSWER", "NOTES")}


def clean(t):
    t = re.sub(r"(?m)^%.*$", "", t)                                   # TeX comments (incl. the licence line)
    t = re.sub(r"\\underbar\{file [^}]*\}", "", t)
    t = re.sub(r"\$\$\\epsfbox\{[^}]*\}\$\$|\\epsfbox\{[^}]*\}", "[figure]", t)
    t = re.sub(r"\\(vskip|hskip|vfil|hfil|noindent|bigskip|medskip|smallskip|goodbreak|filbreak|eject)\b\s*(-?[\d.]+\s*(pt|in|cm))?", " ", t)
    t = re.sub(r"\{\\(bf|it|sl|tt|rm)\s+([^{}]*)\}", r"\2", t)
    t = re.sub(r"\\item\{([^}]*)\}", r"\n\1 ", t)
    t = re.sub(r"\\(underbar|centerline|hbox|vbox|line)\{([^{}]*)\}", r"\2", t)
    t = re.sub(r"[ \t]+", " ", t)
    return re.sub(r"\n\s*\n\s*\n+", "\n\n", t).strip()


def main():
    sheets = collections.defaultdict(list)
    for f in sorted(os.listdir(SRC)):
        if f.endswith(".seq"):
            for q in re.findall(r"(\d{5})\.tex", open(os.path.join(SRC, f), errors="replace").read()):
                sheets[q].append(f[:-4])
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    n = fig = noans = 0
    with open(OUT, "w") as out:
        for f in sorted(os.listdir(SRC)):
            if not re.fullmatch(r"\d{5}\.tex", f):
                continue
            raw = open(os.path.join(SRC, f), errors="replace").read()
            parts = {k: (rx.search(raw).group(1) if rx.search(raw) else "") for k, rx in BLOCK.items()}
            q, a = clean(parts["QUESTION"]), clean(parts["ANSWER"])
            index = [x.strip() for x in re.findall(r"%INDEX%\s*(.+)", parts["NOTES"])]
            notes = clean(parts["NOTES"])
            if len(q) < 20:
                continue
            needs_fig = "[figure]" in q or "[figure]" in a
            lic = re.search(r"released under the ([^\n]+)", parts["QUESTION"])
            rec = dict(id=f"kuphaldt_socratic/{f[:5]}", question=q, answer=a, notes=notes, index_terms=index,
                       worksheets=sheets.get(f[:5], []), needs_figure=needs_fig, has_answer=len(a) > 15,
                       source="Socratic Electronics, Tony R. Kuphaldt", url="https://www.ibiblio.org/kuphaldt/socratic/",
                       license="CC-BY-3.0-US", tier="A",
                       license_evidence="Index page: 'Socratic Electronics by Tony R. Kuphaldt is licensed under a Creative "
                                        "Commons Attribution 3.0 United States License'. Question file: 'released under the "
                                        + (lic.group(1).strip() if lic else "Creative Commons Attribution License") + "'.",
                       written_by="human (author)", authority="G2")
            out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            n += 1
            fig += needs_fig
            noans += not rec["has_answer"]
    print(f"{n} questions; {fig} refer to a figure; {noans} have no substantive answer; "
          f"{n - fig} usable as text; in {len(set(s for v in sheets.values() for s in v))} worksheets -> {OUT}")


if __name__ == "__main__":
    main()
