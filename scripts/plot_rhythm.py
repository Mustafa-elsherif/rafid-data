"""Draw the reporting chart in the findings from docs/report.json."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

DOCS = Path(__file__).resolve().parent.parent / "docs"


def main() -> None:
    rows = json.loads((DOCS / "report.json").read_text())["findings"]["reporting_rhythm"]
    labels = [r["quarter"].replace("-", "\n") for r in rows]
    fig, ax = plt.subplots(figsize=(8, 3.2), layout="constrained")
    ax.plot(labels, [r["share_five_or_more_days"] for r in rows], color="#2a8c7c", linewidth=2.5)
    ax.plot(labels, [r["share_one_or_two_days"] for r in rows], color="#c9a400", linewidth=2.5)
    ax.annotate("news on five days or more", (len(rows) - 6, 0.6), color="#2a8c7c")
    ax.annotate("news on one or two days", (len(rows) - 6, 0.23), color="#9c7f00")
    ax.set_ylim(0, 0.9)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
    ax.set_title("Share of full weeks, 180 countries", loc="left", fontsize=10)
    ax.tick_params(axis="x", labelsize=8)
    ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(DOCS / "rhythm.png", dpi=160, facecolor="white")


if __name__ == "__main__":
    main()
