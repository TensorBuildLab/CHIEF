"""Figures and the source-family table of the manuscript.

    python chief/paper/make_figures.py      # needs matplotlib; reads data/chief/v2/manifest.jsonl and chief/audit/*.json

Writes fig1_composition.png, fig2_topic_coverage.png and table_families.json next to this file.
Tokens are estimated as characters / 4.
"""
import collections
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
INK, MUTED, GRID = "#191919", "#666666", "#e4e4e4"
BLUE, ORANGE = "#257de0", "#f47230"          # categorical slots 1 and 2 of the reference palette
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": GRID, "text.color": INK,
                     "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": INK})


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


def fig1():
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
    fig, ax = plt.subplots(figsize=(7.2, 3.7), dpi=200)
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
    fig.savefig(os.path.join(HERE, "fig1_composition.png"))


def fig2():
    def load(name):
        return sorted(r["auth_tok"] for r in json.load(open(os.path.join(REPO, "chief/audit", name))))
    v1, v2 = load("topic_audit_2026-12-03.json"), load("topic_audit_2026-12-07_after_phaseB_all.json")
    fig, ax = plt.subplots(figsize=(7.2, 3.3), dpi=200)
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
    fig.savefig(os.path.join(HERE, "fig2_topic_coverage.png"))
    below = lambda v: sum(1 for t in v if t < 1e5)
    print("topics under 100k tokens: v1", below(v1), "v2", below(v2))


if __name__ == "__main__":
    fig1()
    fig2()
