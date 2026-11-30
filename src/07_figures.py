"""Figures from outputs/ (run after src/06_analysis.py).

  Figure_1_maps      (a) State share of research (L1, affiliation); (b) relative research intensity (research share /
                     composite burden share), log-spaced bins, deserts outlined
  Figure_2_curve     concentration curve: cumulative research share against cumulative burden share, States ranked by
                     composite burden (ascending); diagonal = research in proportion to burden
  Figure_3_capacity  State research (records, fractional) against composite burden share and against research capacity
                     share, log scales, deserts and hubs labelled
  Figure_S1_flows    affiliation State x study-site State flow matrix (States with at least 5 located records)

Boundaries: India's official boundary (Local Government Directory / Survey of India compilation, udit-001/india-maps-data),
dissolved from districts to the 35 analysis units. Colours: validated reference palette (blue sequential ramp; blue-red
diverging pair with grey midpoint). Every label is checked to lie inside the figure before saving.
Outputs: outputs/figures/*.png (300 dpi), *.pdf (vector), *.tif (1000 dpi)
"""
import ast
import os

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
matplotlib.rcParams["pdf.fonttype"] = 42
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.text  # noqa: E402,F401
import matplotlib.ticker  # noqa: E402,F401
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import BoundaryNorm, ListedColormap  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
OUT = os.path.join(REPO, "outputs", "figures")
GEO = os.path.join(REPO, "data_raw", "boundaries", "districts_lgd.geojson")
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
SEQ = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
DIV = ["#b8292a", "#ec4647", "#f6b0b0", "#efefef", "#9dc8f7", "#338ced", "#1757ac"]   # red = under-researched
RRI_BINS = [0, 0.25, 0.5, 0.8, 1.25, 2, 4, 1e9]
RRI_LAB = ["< 0.25", "0.25–0.5", "0.5–0.8", "0.8–1.25", "1.25–2", "2–4", "> 4"]
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 7, "axes.edgecolor": INK2, "axes.labelcolor": INK,
                     "xtick.color": INK2, "ytick.color": INK2})


def save(fig, name):
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    fb = fig.get_window_extent(r)
    for ax in fig.axes:
        boxes = []
        for t in ax.texts:
            if not t.get_text():                                   # leader lines are empty-text annotations
                continue
            b = t.get_window_extent(r)
            if b.x0 < fb.x0 - 1 or b.x1 > fb.x1 + 1 or b.y0 < fb.y0 - 1 or b.y1 > fb.y1 + 1:
                raise SystemExit(f"{name}: label outside the figure: {t.get_text()}")
            for o, ot in boxes:                                   # no two labels in one panel may overlap
                if b.overlaps(o):
                    raise SystemExit(f"{name}: labels overlap: {t.get_text()!r} and {ot!r}")
            boxes.append((b, t.get_text()))
    os.makedirs(OUT, exist_ok=True)
    for ext, dpi in (("png", 300), ("pdf", None), ("tif", 1000)):
        fig.savefig(os.path.join(OUT, f"{name}.{ext}"), bbox_inches="tight", **({"dpi": dpi} if dpi else {}),
                    **({"pil_kwargs": {"compression": "tiff_lzw"}} if ext == "tif" else {}))
    plt.close(fig)


def states():
    units = pd.read_csv(os.path.join(REPO, "data", "state_units.csv")).set_index("name")["unit"].to_dict()
    g = gpd.read_file(GEO)
    g["unit"] = g["st_nm"].map(units)
    assert g["unit"].notna().all()
    return g.dissolve(by="unit").reset_index()[["unit", "geometry"]]


def fig_maps(T, G):
    m = G.merge(T, on="unit", how="left")
    assert m["research_share_L1"].notna().all()
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 5.0))
    # (a) research share, sequential bins
    sb = [0, 0.005, 0.01, 0.02, 0.04, 0.08, 1]                                         # top bin not empty
    slab = ["< 0.5%", "0.5–1%", "1–2%", "2–4%", "4–8%", "> 8%"]
    seq6 = SEQ[:4] + SEQ[5:]
    m.plot(column="research_share_L1", cmap=ListedColormap(seq6), norm=BoundaryNorm(sb, len(seq6)), ax=axes[0],
           edgecolor="white", linewidth=0.3)
    for ax_ in axes:                                                           # Delhi is too small to see at this scale
        dp = m[m["unit"] == "Delhi"].geometry.iloc[0].representative_point()
        ax_.annotate("Delhi", (dp.x, dp.y), xytext=(-28, 14), textcoords="offset points", fontsize=5.6, color=INK,
                     arrowprops=dict(arrowstyle="-", color=INK, lw=0.5))
    axes[0].legend(handles=[Patch(fc=c, ec="none", label=l) for c, l in zip(seq6, slab)], loc="upper center",
                   bbox_to_anchor=(0.5, -0.01), ncol=4, frameon=False, fontsize=5.8, title="Share of research",
                   title_fontsize=6.2)
    axes[0].set_title("(a) Where research is done (affiliation State)", fontsize=7.5, loc="left", color=INK)
    # (b) relative research intensity
    m.plot(column="RRI_L1", cmap=ListedColormap(DIV), norm=BoundaryNorm(RRI_BINS, len(DIV)), ax=axes[1],
           edgecolor="white", linewidth=0.3)
    d = m[m["desert"]]
    d.boundary.plot(ax=axes[1], color=INK, linewidth=1.1)
    for _, r in d.iterrows():
        p = r.geometry.representative_point()
        axes[1].annotate(r["unit"], (p.x, p.y), fontsize=5.6, color=INK, ha="center", va="center",
                         bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.8))
    h = [Patch(fc=c, ec="none", label=l) for c, l in zip(DIV, RRI_LAB)] + [Patch(fc="none", ec=INK, lw=1.1, label="Evidence desert")]
    axes[1].legend(handles=h, loc="upper center", bbox_to_anchor=(0.5, -0.01), ncol=4, frameon=False, fontsize=5.8,
                   title="Research share / burden share", title_fontsize=6.2)
    axes[1].set_title("(b) Research relative to burden", fontsize=7.5, loc="left", color=INK)
    for ax in axes:
        ax.set_axis_off()
    fig.tight_layout()
    save(fig, "Figure_1_maps")


def fig_curve(T, conc):
    o = T.sort_values("burden_composite")
    x = np.concatenate([[0], np.cumsum(o["burden_composite"])])
    y = np.concatenate([[0], np.cumsum(o["research_share_L1"])])
    fig, ax = plt.subplots(figsize=(3.6, 3.6))
    ax.plot([0, 1], [0, 1], color=INK2, lw=0.8, ls="--")
    ax.plot(x, y, color="#257de0", lw=2)
    ax.fill_between(x, y, x, color="#257de0", alpha=0.08, lw=0)
    mn = lambda v: f"{v:.2f}".replace("-", "\u2212")                                    # noqa: E731
    ci_ = conc["conc_index_L1_ci"]
    ax.text(0.03, 0.97, f"Concentration index {mn(conc['conc_index_L1'])}\n(95% CI {mn(ci_[0])} to {mn(ci_[1])})",
            transform=ax.transAxes, va="top", fontsize=6.3, color=INK)
    ax.text(0.62, 0.40, "Research in\nproportion to burden", fontsize=6, color=INK2, rotation=0)
    ax.set_xlabel("Cumulative share of burden\n(States ranked from lowest to highest burden)")
    ax.set_ylabel("Cumulative share of research")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_aspect("equal")
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.grid(color=GRID, lw=0.5)
    ax.set_axisbelow(True)
    fig.tight_layout()
    save(fig, "Figure_2_curve")


def place_labels(ax, fig, pts, all_xy=None):
    """Greedy label placement: each label is a plain text object offset from its point by a fixed number of points;
    try offsets until the label overlaps no placed label and stays inside the axes; labels moved away from the default
    position get a thin leader line (drawn as an empty-text annotation, so it never counts as a label)."""
    from matplotlib.transforms import offset_copy
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    axb = ax.get_window_extent(r)
    placed = []
    dots = [tuple(ax.transData.transform((px, py))) for px, py in (all_xy or [])]
    cand = [(5, 3, "left"), (5, -9, "left"), (-5, 3, "right"), (-5, -9, "right"), (5, 11, "left"), (-5, 11, "right"),
            (5, -17, "left"), (-5, -17, "right"), (12, 18, "left"), (-12, 18, "right"), (12, -24, "left"),
            (-12, -24, "right"), (20, 28, "left"), (-20, 28, "right"), (20, -32, "left"), (-20, -32, "right")]
    for x, y, txt in sorted(pts, key=lambda q: -q[1]):
        for dx, dy, ha in cand:
            t = ax.text(x, y, txt, transform=offset_copy(ax.transData, fig=fig, x=dx, y=dy, units="points"),
                        fontsize=5.6, color=INK, ha=ha, va="bottom")
            bb = t.get_window_extent(r)
            inside = axb.x0 <= bb.x0 and bb.x1 <= axb.x1 and axb.y0 <= bb.y0 and bb.y1 <= axb.y1
            pad = bb.expanded(1.0, 1.0).padded(3)
            covers = any(pad.contains(px, py) for px, py in dots)                  # label must not sit on any dot
            if inside and not covers and not any(pad.overlaps(o) for o in placed):
                placed.append(bb)
                ax.annotate("", xy=(x, y), xytext=(dx, dy), textcoords="offset points",       # every label gets a
                            arrowprops=dict(arrowstyle="-", color=INK2, lw=0.4, shrinkA=0, shrinkB=2))  # leader line
                break
            t.remove()
        else:
            raise SystemExit(f"no free position for label {txt}")


def pct(v, _):
    return f"{100 * v:g}%"


def fig_capacity(T):
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 4.0), sharey=True)
    y = T["records_L1"].clip(lower=0.3)
    cols = np.where(T["desert"], "#ec4647", np.where(T["hub"], "#1757ac", "#9a9a9a"))
    lab = T["desert"] | T["unit"].isin(["Delhi", "Kerala", "Tamil Nadu", "Uttar Pradesh", "Karnataka", "West Bengal", "Maharashtra"])
    for ax, xcol, xl in ((axes[0], "burden_composite", "Share of composite burden"),
                         (axes[1], "capacity_share", "Share of all research output (capacity)")):
        rank = np.where(T["desert"], 5, np.where(T["hub"], 4, 3))                      # deserts drawn on top
        for z in (3, 4, 5):
            k = rank == z
            ax.scatter(T[xcol][k], y[k], s=22, c=cols[k], edgecolor="white", linewidth=0.5, zorder=z)
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlim(T[xcol][T[xcol] > 0].min() / 2, T[xcol].max() * 6)                 # headroom for labels
        ax.set_ylim(0.2, y.max() * 2.5)
        ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(pct))
        ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}"))
        ax.set_xlabel(xl)
        ax.grid(color=GRID, lw=0.5, which="major")
        ax.set_axisbelow(True)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
    axes[0].text(0.02, 0.02, "States with no located record plotted at 0.3", transform=axes[0].transAxes,
                 fontsize=5.6, color=INK2)
    axes[0].set_ylabel("One Health AMR research records (fractional)")
    axes[0].set_title("(a) Research against burden", fontsize=7.5, loc="left", color=INK)
    axes[1].set_title("(b) Research against research capacity", fontsize=7.5, loc="left", color=INK)
    axes[1].legend(handles=[Patch(fc="#ec4647", label="Evidence desert"), Patch(fc="#1757ac", label="Evidence hub"),
                            Patch(fc="#9a9a9a", label="Other")], loc="lower right", frameon=False, fontsize=6)
    fig.tight_layout()                                            # final layout BEFORE labels are placed
    for ax, xcol in ((axes[0], "burden_composite"), (axes[1], "capacity_share")):
        sel = lab if xcol == "burden_composite" else (T["desert"] | T["unit"].isin(["Delhi", "Kerala"]))   # (b) is dense
        place_labels(ax, fig, [(r[xcol], max(r["records_L1"], 0.3), r["unit"]) for _, r in T[sel].iterrows()],
                     all_xy=list(zip(T[xcol], y)))
    save(fig, "Figure_3_capacity")


def fig_flows(F, T):
    keep = T.loc[(T["records_L1"] >= 5) | (T["records_L2"] >= 5), "unit"].tolist()
    M = F.loc[keep, keep]
    fig, ax = plt.subplots(figsize=(6.6, 6.0))
    bins = [0.0001, 1, 2, 5, 10, 20, 1e9]                                                 # records (fractional)
    cmap = ListedColormap(SEQ[1:])
    cmap.set_bad("white")                                                                 # no record: white, not blue
    im = ax.imshow(np.ma.masked_less_equal(M.to_numpy(), 0), cmap=cmap, norm=BoundaryNorm(bins, cmap.N))
    ax.set_xticks(range(len(keep)))
    ax.set_xticklabels(keep, rotation=90, fontsize=5.5)
    ax.set_yticks(range(len(keep)))
    ax.set_yticklabels(keep, fontsize=5.5)
    ax.set_xlabel("Study-site State (title and abstract)")
    ax.set_ylabel("Affiliation State")
    cb = fig.colorbar(im, ax=ax, shrink=0.6, ticks=[1, 2, 5, 10, 20], spacing="uniform")
    cb.ax.set_yticklabels(["1", "2", "5", "10", "20"], fontsize=6)                         # bin boundaries
    cb.set_label("Records (fractional; white = none)", fontsize=6)
    fig.tight_layout()
    save(fig, "Figure_S1_flows")


def main():
    T = pd.read_csv(os.path.join(REPO, "outputs", "state_table.csv"))
    assert "capacity_share" in T                                             # written by src/06_analysis.py
    conc = pd.read_csv(os.path.join(REPO, "outputs", "concentration.csv")).iloc[0]
    conc = {"conc_index_L1": conc["conc_index_L1"], "conc_index_L1_ci": ast.literal_eval(conc["conc_index_L1_ci"])}
    F = pd.read_csv(os.path.join(REPO, "outputs", "flow_matrix.csv"), index_col=0)
    fig_maps(T, states())
    fig_curve(T, conc)
    fig_capacity(T)
    fig_flows(F, T)
    print("figures ->", OUT)


if __name__ == "__main__":
    main()
