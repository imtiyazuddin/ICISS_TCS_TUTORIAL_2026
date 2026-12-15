"""Plot style for the notebooks: light fills, darker borders and text of the same hue.

FHE results are drawn in teal, MPC results in amber, everywhere (slides, notebooks, synthesis).
`slot_row` draws a row of CKKS slots as labelled cells, the way the slides draw packings.
"""
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

# (fill, edge/text) pairs
PALETTE = {
    "teal": ("#CCFBF1", "#0F766E"), "amber": ("#FEF3C7", "#B45309"), "indigo": ("#E0E7FF", "#4338CA"),
    "rose": ("#FFE4E6", "#BE123C"), "emerald": ("#D1FAE5", "#047857"), "sky": ("#E0F2FE", "#0369A1"),
    "violet": ("#EDE9FE", "#6D28D9"), "orange": ("#FFEDD5", "#C2410C"), "lime": ("#ECFCCB", "#4D7C0F"),
    "fuchsia": ("#FAE8FF", "#A21CAF"), "cyan": ("#CFFAFE", "#0E7490"), "slate": ("#F1F5F9", "#475569"),
    "grey": ("#F8FAFC", "#94A3B8"),
}
FEATURE_COLOURS = ["teal", "amber", "indigo", "rose", "emerald", "sky", "violet", "orange", "lime", "fuchsia",
                   "cyan"]
FHE, MPC = PALETTE["teal"][1], PALETTE["amber"][1]
DARK = [PALETTE[c][1] for c in FEATURE_COLOURS]


def style():
    plt.rcParams.update({
        "figure.dpi": 110, "axes.spines.top": False, "axes.spines.right": False,
        "axes.edgecolor": "#475569", "axes.labelcolor": "#1E293B", "xtick.color": "#475569",
        "ytick.color": "#475569", "axes.titleweight": "bold", "axes.titlesize": 11,
        "axes.prop_cycle": plt.cycler(color=DARK), "legend.frameon": False, "font.size": 9,
    })


def cell(ax, x, y, text, colour="slate", w=0.92, h=0.8, fontsize=8, dashed=False):
    fill, edge = PALETTE[colour]
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                facecolor=fill, edgecolor=edge, linewidth=1.1,
                                linestyle="--" if dashed else "-"))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fontsize, color=edge)


def slot_row(ax, labels, colours, y=0.0, x0=0.0, title=None, fontsize=8):
    """One row of slots; labels[i] is the cell text, colours[i] a PALETTE key."""
    for i, (t, c) in enumerate(zip(labels, colours)):
        cell(ax, x0 + i, y, t, c, fontsize=fontsize, dashed=(c == "grey"))
    if title:
        ax.text(x0 - 0.3, y + 0.4, title, ha="right", va="center", fontsize=fontsize + 1, color="#1E293B")


def blank(ax, width, height):
    ax.set_xlim(-0.2, width + 0.2)
    ax.set_ylim(-0.2, height + 0.2)
    ax.set_aspect("equal")
    ax.axis("off")


style()
