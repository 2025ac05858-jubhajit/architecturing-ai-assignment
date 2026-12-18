"""Render print-ready architecture figures for the assignment PDF."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

ROOT = Path(__file__).resolve().parent.parent
FIG_DIR = ROOT / "reports" / "figures"


NAVY = "#1B4F72"
BLUE = "#1A7A9C"
TEAL = "#148A80"
AMBER = "#C47A12"
GREEN = "#1E7A46"
RED = "#A93226"
PURPLE = "#5B3A8A"
SLATE = "#2C3E50"
INK = "#1C2833"
MUTED = "#5D6D7E"
PAPER = "#FBFCFD"
BAND = "#EEF3F7"


def _rounded(ax, x, y, w, h, facecolor, edge=None, lw=1.1, radius=0.08):
    patch = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle=f"round,pad=0.012,rounding_size={radius}",
        linewidth=lw,
        facecolor=facecolor,
        edgecolor=edge or facecolor,
        mutation_aspect=0.6,
        zorder=3,
    )
    ax.add_patch(patch)
    return patch


def _label(ax, x, y, text, size=8.2, weight="bold", color="white", va="center"):
    ax.text(x, y, text, ha="center", va=va, fontsize=size, fontweight=weight, color=color, zorder=4, linespacing=1.15)


def _arrow(ax, x1, y1, x2, y2, color=SLATE, rad=0.0):
    ax.add_patch(
        FancyArrowPatch(
            (x1, y1),
            (x2, y2),
            arrowstyle="-|>",
            mutation_scale=12,
            linewidth=1.15,
            color=color,
            connectionstyle=f"arc3,rad={rad}",
            zorder=2,
        )
    )


def render_system_architecture(path: Path) -> Path:
    fig, ax = plt.subplots(figsize=(13.2, 9.4), dpi=180)
    fig.patch.set_facecolor("white")
    ax.set_xlim(0, 13.2)
    ax.set_ylim(0, 9.4)
    ax.axis("off")
    ax.set_facecolor("white")

    ax.text(
        6.6,
        9.12,
        "L&D Competency, Onboarding & Career Progression System",
        ha="center",
        va="center",
        fontsize=14,
        fontweight="bold",
        color=INK,
    )
    ax.text(
        6.6,
        8.78,
        "Logical architecture  |  AI drafts  ·  humans review and approve  ·  never auto-decide promotion or probation",
        ha="center",
        va="center",
        fontsize=8.2,
        color=MUTED,
    )

    # Run-mode band
    _rounded(ax, 0.25, 8.18, 12.7, 0.46, BAND, edge="#D5DDE4", lw=0.8, radius=0.06)
    ax.text(1.35, 8.41, "Run modes", ha="center", va="center", fontsize=7.4, fontweight="bold", color=MUTED)
    modes = [("Batch", "pre-joining / sweeps", 4.0), ("On-demand", "Week-1 / nomination / PoC tag", 7.2), ("Event-driven", "leave / crunch / deadline", 10.5)]
    for title, sub, cx in modes:
        _rounded(ax, cx - 1.35, 8.24, 2.7, 0.34, NAVY, radius=0.05)
        _label(ax, cx, 8.41, f"{title}  ·  {sub}", size=6.6, weight="normal")

    # Sources
    ax.text(0.4, 7.92, "1. Multi-source inputs", ha="left", va="center", fontsize=8, fontweight="bold", color=NAVY)
    sources = [
        (0.35, "Employee &\nrole profiles", "resume, JD, interview,\nappraisal, 360"),
        (3.55, "Learning &\nrubric catalogue", "modules, prereqs,\neval templates"),
        (6.75, "Schedule &\nworkload signals", "leave, shifts,\nrelease / PoC events"),
        (9.95, "Adhoc documents", "Week-1 notes, KT,\ntranscripts, PoC brief"),
    ]
    for x, title, sub in sources:
        _rounded(ax, x, 6.72, 2.9, 1.08, BLUE, radius=0.08)
        _label(ax, x + 1.45, 7.38, title, size=8.0)
        _label(ax, x + 1.45, 6.98, sub, size=6.4, weight="normal")

    for x, _, _ in sources:
        _arrow(ax, x + 1.45, 6.72, 6.6, 6.38)

    # Bronze
    _rounded(ax, 3.15, 5.78, 6.9, 0.58, SLATE, radius=0.07)
    _label(ax, 6.6, 6.18, "Bronze  —  raw payload + source URI + content hash + provenance + retry log", size=8.0)
    _label(ax, 6.6, 5.95, "SQLite bronze_objects  +  files under outputs/bronze", size=6.5, weight="normal")

    _arrow(ax, 6.6, 5.78, 6.6, 5.52)

    # Gates
    _rounded(ax, 3.55, 4.88, 6.1, 0.62, AMBER, radius=0.07)
    _label(ax, 6.6, 5.32, "Quality gates  (before the feature pipeline)", size=8.2)
    _label(ax, 6.6, 5.06, "schema · consent · JD/rubric freshness · feedback conflict · schedule · PII/DPDP", size=6.5, weight="normal")

    _arrow(ax, 5.4, 4.88, 3.4, 4.52)
    _arrow(ax, 7.8, 4.88, 9.9, 4.52)

    # Silver / quarantine
    _rounded(ax, 1.15, 3.78, 4.5, 0.72, GREEN, radius=0.07)
    _label(ax, 3.4, 4.28, "PASS  →  Silver (cleansed)", size=8.2)
    _label(ax, 3.4, 4.02, "PII-masked packet  ·  DPDP purpose-limited", size=6.5, weight="normal")

    _rounded(ax, 7.55, 3.78, 4.5, 0.72, RED, radius=0.07)
    _label(ax, 9.8, 4.28, "FAIL  →  Quarantine", size=8.2)
    _label(ax, 9.8, 4.02, "isolate record  ·  skip plan  ·  keep audit", size=6.5, weight="normal")

    ax.text(0.4, 3.52, "2. Multi-layer storage (from Silver only)", ha="left", va="center", fontsize=8, fontweight="bold", color=NAVY)

    stores = [
        (0.35, PURPLE, "OLAP warehouse", "DuckDB  ·  quality &\ncapacity facts"),
        (3.55, "#1F618D", "Vector / document", "JDs, modules, rubrics,\nKT / PoC guides"),
        (6.75, TEAL, "Feature store", "offline = online\nPIT  ·  no leakage"),
        (9.95, NAVY, "OLTP plans", "active drafts,\ntimelines, versions"),
    ]
    for x, color, title, sub in stores:
        _rounded(ax, x, 2.28, 2.9, 1.08, color, radius=0.08)
        _label(ax, x + 1.45, 2.95, title, size=8.0)
        _label(ax, x + 1.45, 2.55, sub, size=6.4, weight="normal")
        _arrow(ax, 3.4, 3.78, x + 1.45, 3.36)

    for x, _, _, _ in stores:
        _arrow(ax, x + 1.45, 2.28, 6.6, 1.98)

    # Decision layer
    ax.text(0.4, 2.08, "3. Decision layer  (draft only)", ha="left", va="center", fontsize=8, fontweight="bold", color=NAVY)
    _rounded(ax, 1.4, 1.18, 5.0, 0.78, "#1A5276", radius=0.07)
    _label(ax, 3.9, 1.68, "Plan & evaluation engine", size=8.2)
    _label(ax, 3.9, 1.38, "retrieval + rules  ·  prereq order  ·  rubric / reviewer", size=6.4, weight="normal")

    _rounded(ax, 6.8, 1.18, 5.0, 0.78, "#117A65", radius=0.07)
    _label(ax, 9.3, 1.68, "Schedule recalc engine", size=8.2)
    _label(ax, 9.3, 1.38, "event in  ·  shift dates  ·  versioned timeline diff", size=6.4, weight="normal")

    _arrow(ax, 6.6, 1.18, 6.6, 0.92)

    # HITL
    _rounded(ax, 1.4, 0.22, 10.4, 0.68, "#0E6655", radius=0.07)
    _label(ax, 6.6, 0.68, "Human-in-the-loop review  —  draft_pending_human_review", size=8.2)
    _label(
        ax,
        6.6,
        0.42,
        "Employee  ·  Manager / PoC manager  ·  L&D partner  ·  SME assessor     |     RBAC + DPDP purpose limitation",
        size=6.5,
        weight="normal",
    )

    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, bbox_inches="tight", facecolor="white", pad_inches=0.18)
    plt.close(fig)
    return path


def render_pipeline_dag(path: Path) -> Path:
    fig, ax = plt.subplots(figsize=(13.2, 3.9), dpi=180)
    fig.patch.set_facecolor("white")
    ax.set_xlim(0, 13.2)
    ax.set_ylim(0, 3.9)
    ax.axis("off")

    ax.text(
        6.6,
        3.55,
        "Orchestrated DAG  (batch) with on-demand and event-driven entry points",
        ha="center",
        va="center",
        fontsize=12,
        fontweight="bold",
        color=INK,
    )

    stages = [
        (0.3, BLUE, "Ingest", "Bronze +\nprovenance"),
        (2.45, AMBER, "Quality\ngates", "pass / quarantine"),
        (4.6, TEAL, "Feature\nstore", "same fn\noffline & online"),
        (6.75, NAVY, "Plan &\nrubrics", "HITL draft"),
        (8.9, GREEN, "Schedule\nlistener", "vN → vN+1 diff"),
        (11.05, PURPLE, "Drift &\nwarehouse", "review queue\nonly"),
    ]
    y = 1.35
    h = 1.45
    w = 1.95
    for i, (x, color, title, sub) in enumerate(stages):
        _rounded(ax, x, y, w, h, color, radius=0.08)
        _label(ax, x + w / 2, y + 0.95, title, size=8.4)
        _label(ax, x + w / 2, y + 0.42, sub, size=6.5, weight="normal")
        if i < len(stages) - 1:
            _arrow(ax, x + w, y + h / 2, stages[i + 1][0], y + h / 2)

    ax.text(
        6.6,
        0.55,
        "On-demand joins at Feature store  ·  schedule events join at Schedule listener  ·  a quarantine does not abort the rest of the batch",
        ha="center",
        va="center",
        fontsize=7.4,
        color=MUTED,
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, bbox_inches="tight", facecolor="white", pad_inches=0.18)
    plt.close(fig)
    return path


def main() -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    a = render_system_architecture(FIG_DIR / "system_architecture.png")
    b = render_pipeline_dag(FIG_DIR / "pipeline_dag.png")
    print(a)
    print(b)


if __name__ == "__main__":
    main()
