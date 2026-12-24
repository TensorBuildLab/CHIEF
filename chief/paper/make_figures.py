"""Figures, the graphical abstract and the source-family table of the manuscript.

    python chief/paper/make_figures.py      # needs matplotlib; reads data/chief/v2/manifest.jsonl, chief/audit/*.json,
                                            # chief/paper/rag_utility.json

Writes next to this file: fig1..fig4 as PNG (placed in the Word file) and table_families.json; and to submission/:
Figure_1.pdf ... Figure_4.pdf (vector, fonts embedded, one graph per file) and graphical_abstract.pdf / .tiff.
Tokens are estimated as characters / 4. Colours are the first slots of a colour-vision-checked categorical palette.
"""
import collections
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
SUB = os.path.join(HERE, "submission")
INK, MUTED, GRID = "#191919", "#666666", "#e4e4e4"
BLUE, ORANGE, AQUA, YELLOW = "#257de0", "#f47230", "#00b894", "#f2a600"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": GRID, "text.color": INK,
                     "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": INK,
                     "pdf.fonttype": 42, "ps.fonttype": 42})


def save(fig, n, name):
    os.makedirs(SUB, exist_ok=True)
    fig.savefig(os.path.join(HERE, f"fig{n}_{name}.png"), dpi=300)
    fig.savefig(os.path.join(SUB, f"Figure_{n}.pdf"))
    plt.close(fig)


def family(r):
    g, s, k = r["group"], r.get("source") or "", r["kind"]
    if k == "government research report":
        return "NIST research reports (US)"
    if k == "guide specification":
        return "US federal guide specifications"
    if k == "regulation":
        return "US federal regulations"
    if k == "software or schema documentation":
        return "Software and schema documentation"
    if k == "course material":
        return "College course materials (SkillsCommons)"
    if k == "open textbook":
        return "Open textbooks"
    if g == "open_b" and s in ("hse", "govuk", "nsw", "ausgov", "iea"):
        return "UK, Australian and IEA public bodies"
    return "US federal manuals, criteria and guidance"


def pipeline(ax, compact=False):
    """Method overview: five stages and what each one records."""
    stages = [("1  Discover\nand list", "publisher interface,\nsitemap, index or\nbounded crawl", "every listed\ndocument"),
              ("2  Screen\nby rule", "title, series, type\nand file content,\nin code", "decision and reason\nper document"),
              ("3  Read\nthe licence", "statement in the\ndocument, publisher\nterms, or\nauthorship rule", "evidence text,\nbasis and tier\n(A, A-SA, B)"),
              ("4  Extract\nand assemble", "text extraction;\nthird-party pages\nand duplicates out;\nno rewriting", "authority grade\n(G1 to G3), hash,\ndropped records"),
              ("5  Use\nand measure", "coverage audit of\n148 topics; retrieval\nfor question\nanswering", "tokens and documents\nper topic; accuracy")]
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 40)
    ax.axis("off")
    w, gap, x0 = 17.2, 3.2, 0.6
    for i, (head, body, rec) in enumerate(stages):
        x = x0 + i * (w + gap)
        ax.add_patch(FancyBboxPatch((x, 17), w, 21, boxstyle="round,pad=0.3,rounding_size=1.2", fc="#eef4fc", ec=BLUE, lw=1.2))
        ax.text(x + w / 2, 33.8, head, ha="center", va="center", fontsize=7.6, fontweight="bold", color=INK, linespacing=1.25)
        ax.text(x + w / 2, 23.6, body, ha="center", va="center", fontsize=6.6, color=INK, linespacing=1.35)
        ax.add_patch(FancyBboxPatch((x, 2), w, 10.5, boxstyle="round,pad=0.3,rounding_size=1.2", fc="white", ec=MUTED, lw=0.8, ls=(0, (3, 2))))
        ax.text(x + w / 2, 7.2, rec, ha="center", va="center", fontsize=6.4, color=INK, linespacing=1.35)
        ax.add_patch(FancyArrowPatch((x + w / 2, 16.4), (x + w / 2, 13.2), arrowstyle="-|>", mutation_scale=8, color=MUTED, lw=0.8))
        if i < len(stages) - 1:
            ax.add_patch(FancyArrowPatch((x + w + 0.5, 27.5), (x + w + gap - 0.5, 27.5), arrowstyle="-|>", mutation_scale=10, color=BLUE, lw=1.4))


def fig1():
    fig, ax = plt.subplots(figsize=(7.4, 2.9))
    pipeline(ax)
    fig.subplots_adjust(left=0.01, right=0.99, top=0.99, bottom=0.01)
    save(fig, 1, "method")
    # graphical abstract: the same diagram with a headline, 13 cm wide and at least 1328 pixels
    fig, ax = plt.subplots(figsize=(5.12, 2.35))
    pipeline(ax)
    ax.set_ylim(0, 49)
    ax.text(50, 44, "A building-operations knowledge base with recorded licence evidence:\n5,668 human-written documents; dashed boxes show what each stage records",
            ha="center", va="center", fontsize=5.6, fontweight="bold", color=INK, linespacing=1.3)
    for t in ax.texts[:-1]:
        t.set_fontsize(t.get_fontsize() * 0.7)
    fig.subplots_adjust(left=0.01, right=0.99, top=0.99, bottom=0.01)
    fig.savefig(os.path.join(SUB, "graphical_abstract.pdf"))
    fig.savefig(os.path.join(SUB, "graphical_abstract.tiff"), dpi=300, pil_kwargs={"compression": "tiff_lzw"})
    plt.close(fig)


def fig2():
    fam = collections.defaultdict(lambda: collections.Counter())
    for l in open(os.path.join(REPO, "data/chief/v2/manifest.jsonl")):
        r = json.loads(l)
        f = family(r)
        fam[f]["docs"] += 1
        fam[f]["chars"] += r["n_chars"]
        fam[f]["words"] += r["n_words"]
        fam[f]["open_chars" if r["tier"] in ("A", "A-SA") else "b_chars"] += r["n_chars"]
        fam[f]["grade_" + r["grade"]] += 1
    rows = sorted(fam.items(), key=lambda x: x[1]["chars"])
    json.dump({k: dict(v) for k, v in rows[::-1]}, open(os.path.join(HERE, "table_families.json"), "w"), indent=1)
    fig, ax = plt.subplots(figsize=(7.2, 3.7))
    y = range(len(rows))
    a = [v["open_chars"] / 4e6 for _, v in rows]
    b = [v["b_chars"] / 4e6 for _, v in rows]
    ax.barh(y, a, height=0.55, color=BLUE, label="Open tier (public domain, CC BY, OGL, share-alike)", edgecolor="white", linewidth=1)
    ax.barh(y, b, left=a, height=0.55, color=ORANGE, label="Research-only tier (authorship or licence not established)", edgecolor="white", linewidth=1)
    for i, (_, v) in enumerate(rows):
        ax.text(v["chars"] / 4e6 + 0.5, i, f"{v['chars'] / 4e6:.1f} M  ({v['docs']:,} documents)", va="center", fontsize=8, color=INK)
    ax.set_yticks(list(y))
    ax.set_yticklabels([k for k, _ in rows])
    ax.set_xlabel("Tokens (millions, estimated as characters / 4)")
    ax.set_xlim(0, max(x + z for x, z in zip(a, b)) * 1.62)
    ax.xaxis.grid(True, color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.legend(loc="lower left", bbox_to_anchor=(-0.02, 1.0), ncol=1, frameon=False, fontsize=8)
    fig.tight_layout()
    save(fig, 2, "composition")


def fig3():
    def load(name):
        return sorted(r["auth_tok"] for r in json.load(open(os.path.join(REPO, "chief/audit", name))))
    v1, v2 = load("topic_audit_2026-12-03.json"), load("topic_audit_2026-12-07_after_phaseB_all.json")
    fig, ax = plt.subplots(figsize=(7.2, 3.3))
    x = range(1, len(v1) + 1)
    floor = 1e3                                           # topics with no text are drawn at the axis floor
    ax.plot(x, [max(t, floor) for t in v1], color=ORANGE, linewidth=2)
    ax.plot(x, [max(t, floor) for t in v2], color=BLUE, linewidth=2)
    ax.axhline(1e5, color=MUTED, linewidth=0.8, linestyle=(0, (4, 3)))
    ax.text(len(v1) + 1, 1e5 * 1.18, "target: 100k tokens", color=MUTED, fontsize=8, ha="right")
    ax.set_yscale("log")
    ax.set_ylim(floor, max(v2) * 2.5)
    ax.set_xlim(1, len(v1) + 26)
    ax.set_xticks([1, 25, 50, 75, 100, 125, 148])
    ax.text(len(v1) + 2, v1[-1], "Version 1\n(Nov 2026)", color=INK, fontsize=8, va="center")
    ax.text(len(v1) + 2, v2[-1], "Version 2\n(Dec 2026)", color=INK, fontsize=8, va="center")
    ax.set_xlabel("148 operations topics, sorted by amount of text within each version")
    ax.set_ylabel("Authoritative tokens (log scale)")
    ax.yaxis.grid(True, color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    fig.tight_layout()
    save(fig, 3, "topic_coverage")


def fig4():
    p = os.path.join(HERE, "rag_utility.json")
    if not os.path.exists(p):
        print("no rag_utility.json yet: Figure 4 skipped")
        return
    res = json.load(open(p))["models"]
    order = [m for m in ("qwen3.5-2b", "qwen3.5-4b", "qwen3.5-9b") if m in res]
    conds = [("none", "Closed book", MUTED, "o"), ("v1_general", "Papers, Wikipedia, Stack Exchange", YELLOW, "s"),
             ("K_open", "Knowledge base, open tiers only", AQUA, "D"), ("K", "Knowledge base, all tiers", BLUE, "o")]
    fig, ax = plt.subplots(figsize=(7.2, 2.9))
    off = {c: (i - 1.5) * 0.17 for i, (c, *_) in enumerate(conds)}
    for j, m in enumerate(order):
        for c, lab, col, mk in conds:
            v = res[m]["conditions"].get(c)
            if not v:
                continue
            yy = j - off[c]
            ax.plot([100 * v["ci95"][0], 100 * v["ci95"][1]], [yy, yy], color=col, lw=1.6, solid_capstyle="round")
            ax.plot(100 * v["acc"], yy, mk, color=col, ms=6.5, mec="white", mew=1, label=lab if j == 0 else None)
            ax.text(100 * v["ci95"][1] + 0.5, yy, f"{100 * v['acc']:.1f}", va="center", fontsize=7.5, color=INK)
    ax.set_yticks(range(len(order)))
    ax.set_yticklabels([m.replace("qwen", "Qwen").replace("b", "B") for m in order])
    ax.invert_yaxis()
    ax.set_xlabel("Accuracy on 1,279 examination questions (%), with 95% interval")
    ax.xaxis.grid(True, color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.legend(loc="lower left", bbox_to_anchor=(-0.02, 1.0), ncol=2, frameon=False, fontsize=8)
    fig.tight_layout()
    save(fig, 4, "retrieval")


if __name__ == "__main__":
    fig1()
    fig2()
    fig3()
    fig4()
