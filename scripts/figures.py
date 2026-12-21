"""Draw the paper's figures into paper/figures/ (SVG and PNG), in the series' style: every answer
shown as a dot, one fixed colour per assistant, readable in black and white. Reads only the CSV
files in data/, so it runs on the published repository as it is.

Figure 1: per answer, the share of its business names that came back in the other answer from the
same assistant, and the share of a GPT-6.2 Sol answer's names found in either Claude answer. The
mark on each row is the figure the paper's text gives: the median for the first two rows, and the
mean for the third, where the median is 0.
Figure 2: what the answers' cited links pointed to, per assistant.

Usage: python scripts/figures.py
"""
import csv
import random
import statistics
import sys
from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data"
OUT = HERE.parent / "paper" / "figures"
COLOUR = {"chatgpt": "#0072B2", "claude": "#D55E00", "cross": "#8a8a86"}
MARKER = {"chatgpt": "D", "claude": "o", "cross": "s"}
INK, MUTED, GRID = "#2b2b2b", "#8a8a86", "#e6e6e3"


def style(ax, axis="x"):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.grid(axis=axis, color=GRID, linewidth=0.6, zorder=0)


def half_up(x):
    """Round halves up, as scripts/build.py does for the text."""
    return int(Decimal(str(round(x, 9))).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def read(name):
    with (DATA / name).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def per_answer():
    shares = defaultdict(list)
    for row in read("names_came_back_per_answer.csv"):
        shares[row["measure"]].append(int(row["names_found"]) / int(row["names_in_answer"]))
    return shares


def figure1():
    shares = per_answer()
    rows = [("GPT-6.2 Sol, asked again", shares["GPT-6.2 Sol asked again"], "chatgpt", "median"),
            ("Claude Sonnet 5.5, asked again", shares["Claude Sonnet 5.5 asked again"], "claude", "median"),
            ("GPT-6.2 Sol's names in\neither Claude answer", shares["GPT-6.2 Sol names in either Claude answer"],
             "cross", "mean")]
    fig, ax = plt.subplots(figsize=(6.6, 3.0))
    rng = random.Random(20261122)
    for y, (label, vals, key, stat) in enumerate(rows):
        ys = [y + rng.uniform(-0.22, 0.22) for _ in vals]
        ax.scatter([v * 100 for v in vals], ys, s=11, marker=MARKER[key], color=COLOUR[key],
                   edgecolors=INK, linewidths=0.3, alpha=0.6, zorder=3)
        mark = (statistics.median(vals) if stat == "median" else statistics.mean(vals)) * 100
        ax.plot([mark, mark], [y - 0.32, y + 0.32], color=INK, linewidth=1.8, zorder=4)
        ax.text(mark + 1.5, y - 0.34, "%s %d%%" % (stat, half_up(mark)), fontsize=7, color=INK, va="bottom",
                zorder=5, bbox=dict(facecolor="#ffffff", edgecolor="none", pad=0.6))
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([r[0] for r in rows], fontsize=8)
    ax.invert_yaxis()
    ax.set_xlim(-3, 103)
    ax.set_xlabel("Share of an answer's business names that came back (%)", fontsize=8)
    ax.tick_params(axis="x", labelsize=8)
    style(ax)
    fig.tight_layout()
    return fig


def figure2():
    s = defaultdict(dict)
    for row in read("cited_links.csv"):
        eng = "chatgpt" if row["assistant"] == "GPT-6.2 Sol" else "claude"
        s[eng][row["link_kind"]] = int(row["links"])
    kinds = [("directory", "Directory or review site", "#4d4d4d", ""),
             ("own_site", "The firm's own website", "#ffffff", "////"),
             ("best_of_list", "'Best of' list by someone else", "#bdbdbd", ""),
             ("other", "Other", "#ffffff", "")]
    fig, ax = plt.subplots(figsize=(6.6, 1.9))
    for y, (eng, label) in enumerate((("chatgpt", "GPT-6.2 Sol"), ("claude", "Claude Sonnet 5.5"))):
        total = sum(s[eng].values())
        left = 0
        for key, name, fill, hatch in kinds:
            share = 100.0 * s[eng].get(key, 0) / total
            ax.barh(y, share, left=left, color=fill, edgecolor=INK, linewidth=0.6, hatch=hatch,
                    label=name if y == 0 else None, zorder=3)
            if share >= 8:
                ax.text(left + share / 2, y, "%d%%" % round(share), ha="center", va="center", fontsize=7.5,
                        color="#ffffff" if fill == "#4d4d4d" else INK, zorder=4,
                        bbox=dict(facecolor="#ffffff", edgecolor="none", pad=1.2) if hatch else None)
            left += share
    ax.set_yticks([0, 1])
    ax.set_yticklabels(["GPT-6.2 Sol", "Claude Sonnet 5.5"], fontsize=8)
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    ax.set_xlabel("Share of cited links (%)", fontsize=8)
    ax.tick_params(axis="x", labelsize=8)
    ax.legend(fontsize=7, ncol=4, frameon=False, loc="upper center", bbox_to_anchor=(0.45, -0.45))
    style(ax)
    fig.tight_layout()
    return fig


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": "Palatino Linotype", "svg.fonttype": "none", "axes.edgecolor": MUTED})
    for name, fig in (("fig1-names-came-back", figure1()), ("fig2-cited-links", figure2())):
        for ext in ("svg", "png"):
            fig.savefig(OUT / ("%s.%s" % (name, ext)), dpi=200, bbox_inches="tight")
        plt.close(fig)
        print("wrote", name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
