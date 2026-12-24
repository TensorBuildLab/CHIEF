"""Build the submission files for Advanced Engineering Informatics and check them against the Guide for Authors.

    python chief/paper/build_submission.py        # needs pandoc on PATH or in $PANDOC

Sources (markdown, next to this file): manuscript.md, title_page.md, highlights.md, cover_letter.md,
supplementary_material.md. Output: submission/*.docx and submission/CHECK_REPORT.txt.
The checks are the countable rules of the guide as recorded in AEI_REQUIREMENTS.md: abstract of at most 250
words; 1 to 7 keywords without "and" or "of"; 3 to 5 highlights of at most 85 characters; numbered sections; every
figure and table cited; references numbered in order of first citation, each cited and each listed; required
end sections present; items still marked [OPEN].
"""
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SUB = os.path.join(HERE, "submission")
PANDOC = os.environ.get("PANDOC") or shutil.which("pandoc") or "/srv/data1/liangzhang/root/anaconda3/bin/pandoc"


def docx(src, dst):
    subprocess.run([PANDOC, src, "-o", os.path.join(SUB, dst), "--resource-path", HERE], check=True, cwd=HERE)


def main():
    os.makedirs(SUB, exist_ok=True)
    rep = []
    ok = lambda cond, msg: rep.append(("PASS  " if cond else "FAIL  ") + msg)
    ms = open(os.path.join(HERE, "manuscript.md")).read()
    body, _, refs = ms.partition("\n## References\n")

    m = re.search(r"\n## Abstract\n(.*?)\n\*\*Keywords:\*\*(.*?)\n", ms, re.S)
    abstract, kw = m.group(1).strip(), [k.strip() for k in m.group(2).split(";") if k.strip()]
    n = len(re.findall(r"\b[\w'’.-]+\b", abstract))
    ok(n <= 250, f"abstract {n} words (limit 250)")
    ok(not re.search(r"\[\d+\]", abstract), "abstract has no reference numbers")
    ok(1 <= len(kw) <= 7, f"{len(kw)} keywords (1 to 7): {'; '.join(kw)}")
    ok(not any(re.search(r"\b(and|of)\b", k, re.I) for k in kw), "no keyword contains 'and' or 'of'")

    heads = re.findall(r"^(#{2,4}) (.+)$", body, re.M)
    unnumbered = {"Abstract", "CRediT authorship contribution statement", "Declaration of competing interest",
                  "Funding", "Data availability", "Acknowledgements",
                  "Declaration of generative AI and AI-assisted technologies in the manuscript preparation process"}
    bad = [h for lv, h in heads if h not in unnumbered and not re.match(r"(\d+(\.\d+)*\.?|Appendix [A-Z]\.) ", h)]
    ok(not bad, "all sections numbered" + (f"; not numbered: {bad}" if bad else ""))
    for need in sorted(unnumbered - {"Abstract"}):
        ok(any(h == need for _, h in heads), f"section present: {need}")
    order = [h for _, h in heads]
    ok(order[-1].startswith("Declaration of generative AI"), "generative AI declaration is the last section before the references")

    figs = sorted(set(int(x) for x in re.findall(r"\*\*Fig\. (\d+)\.\*\*", ms)))
    for f in figs:
        ok(len(re.findall(rf"Fig\. {f}\b", body)) >= 2, f"Fig. {f} cited in the text")
        ok(os.path.exists(os.path.join(SUB, f"Figure_{f}.pdf")), f"separate file Figure_{f}.pdf")
    tabs = sorted(set(int(x) for x in re.findall(r"\*\*Table (\d+)\.\*\*", ms)))
    for t in tabs:
        ok(len(re.findall(rf"Table {t}\b", body)) >= 2, f"Table {t} cited in the text")
    ok(figs == list(range(1, len(figs) + 1)) and tabs == list(range(1, len(tabs) + 1)), f"figures {figs} and tables {tabs} numbered consecutively")

    listed = [int(x) for x in re.findall(r"^\[(\d+)\] ", refs, re.M)]
    cited = []
    for grp in re.findall(r"\[(\d+(?:[,–-] ?\d+)*)\]", body):
        for part in re.split(r", ?", grp):
            a, _, b = part.partition("–") if "–" in part else part.partition("-")
            for k in range(int(a), int(b or a) + 1):
                if k not in cited:
                    cited.append(k)
    ok(listed == list(range(1, len(listed) + 1)), f"{len(listed)} references listed, numbered consecutively")
    ok(cited == sorted(cited), "references numbered in order of first citation" + ("" if cited == sorted(cited) else f": {cited}"))
    ok(set(cited) == set(listed), f"every reference cited and every citation listed (cited only: {sorted(set(cited) - set(listed))}; listed only: {sorted(set(listed) - set(cited))})")
    ok(not re.search(r"\b(organization|color|analyze|modeling|center|program)\b", body.replace("`", "")),
       "British spelling: no 'organization', 'color', 'analyze', 'modeling', 'center', 'program' in running text")

    hl = [l[2:].strip() for l in open(os.path.join(HERE, "highlights.md")) if l.startswith("- ")]
    ok(3 <= len(hl) <= 5, f"{len(hl)} highlights (3 to 5)")
    for h in hl:
        ok(len(h) <= 85, f"highlight {len(h)} characters (limit 85): {h}")

    ga = os.path.join(SUB, "graphical_abstract.tiff")
    if os.path.exists(ga):
        try:
            from PIL import Image
            w, h = Image.open(ga).size
            ok(w >= 1328 and w > h, f"graphical abstract {w} x {h} pixels (at least 1328 wide, landscape)")
        except ImportError:
            rep.append("NOTE  graphical abstract size not checked (PIL missing)")

    docx("manuscript.md", "manuscript.docx")
    for s in ("title_page", "highlights", "cover_letter", "supplementary_material"):
        if os.path.exists(os.path.join(HERE, s + ".md")):
            docx(s + ".md", s + ".docx")
    opens = {}
    for s in ("manuscript", "title_page", "cover_letter", "highlights", "supplementary_material"):
        p = os.path.join(HERE, s + ".md")
        if os.path.exists(p):
            opens[s] = re.findall(r"\[OPEN:[^\]]*\]", open(p).read())
    rep.append("")
    rep.append("Items only the authors can complete:")
    for s, v in opens.items():
        for o in v:
            rep.append(f"OPEN  {s}: {o}")
    rep.append("OPEN  declaration of competing interests: make it with Elsevier's declarations tool and upload the .docx")
    rep.append("OPEN  research data: deposit data/chief/release/chief-k-v2.0 and enter the link at submission")
    out = "\n".join(rep)
    open(os.path.join(SUB, "CHECK_REPORT.txt"), "w").write(out + "\n")
    print(out)
    print("\nfiles:", ", ".join(sorted(os.listdir(SUB))))
    return 1 if any(r.startswith("FAIL") for r in rep) else 0


if __name__ == "__main__":
    sys.exit(main())
