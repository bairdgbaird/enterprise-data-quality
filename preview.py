import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import csv, json, pathlib
from collections import Counter

P = pathlib.Path(__file__).resolve().parent
a = json.loads((P / "audit.json").read_text())
with (P / "Data/DIM_Results.csv").open() as f:
    rows = [
        r for r in csv.DictReader(f) if r["Current Snapshot"] == "Yes" and r["Rule Result"] == "1"
    ]
fig = plt.figure(figsize=(16, 12), dpi=120, facecolor="#eef3f5")
blue = "#17374a"
teal = "#277e91"
fig.text(
    0.03,
    0.955,
    "DATA INTEGRITY MONITOR  /  ENTERPRISE DATA QUALITY",
    fontsize=23,
    color=blue,
    weight="bold",
)
fig.text(
    0.03,
    0.927,
    "SYNTHETIC PORTFOLIO DEMONSTRATION  •  6 month-end snapshots  •  Latest: Dec 31, 2026",
    fontsize=11,
    color="#536c79",
)
for x, label, val in zip(
    [0.03, 0.27, 0.51, 0.75],
    ["OPEN EXCEPTIONS", "DISTINCT RECORDS", "CRITICAL EXCEPTIONS", "RULES WITH EXCEPTIONS"],
    [
        a["latest_exceptions"],
        a["latest_affected_records"],
        a["critical_exceptions"],
        len(a["by_rule"]),
    ],
):
    ax = fig.add_axes([x, 0.81, 0.22, 0.085], facecolor="white")
    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    ax.text(0.05, 0.72, label, transform=ax.transAxes, color=teal, weight="bold", fontsize=10)
    ax.text(0.05, 0.13, str(val), transform=ax.transAxes, color=blue, weight="bold", fontsize=28)


def panel(rect, title):
    ax = fig.add_axes(rect, facecolor="white")
    ax.set_title(title, loc="left", color=blue, weight="bold", fontsize=12, pad=12)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.tick_params(length=0, labelcolor="#355566", labelsize=9)
    return ax


ax = panel([0.25, 0.46, 0.35, 0.29], "Affected records by validation rule")
items = sorted(a["by_rule"].items(), key=lambda i: (i[1], i[0]))
n, v = zip(*items)
ax.barh(n, v, color=teal)
ax.set_xlim(0, max(v) + 3)
ax.set_xticks([])
ax.bar_label(ax.containers[0], padding=3, color=blue, fontsize=9)
ax = panel([0.67, 0.63, 0.29, 0.12], "Open exceptions by snapshot")
m = list(a["by_snapshot"])
v = list(a["by_snapshot"].values())
ax.plot(range(6), v, marker="o", color=teal, lw=2)
ax.set_xticks(range(6), [x[5:7] for x in m])
ax.set_ylim(0, 300)
ax.grid(axis="y", alpha=0.2)
ax.set_yticks([0, 100, 200, 300])
for i, vv in enumerate(v):
    ax.text(i, vv + 12, str(vv), ha="center", fontsize=8, color=blue)
ax = panel([0.74, 0.46, 0.22, 0.115], "Open exceptions by function")
n, v = zip(*sorted(a["by_function"].items(), key=lambda i: i[1]))
ax.barh(n, v, color=teal)
ax.set_xlim(0, 31)
ax.set_xticks([])
ax.bar_label(ax.containers[0], padding=3, fontsize=9, color=blue)
fig.text(0.03, 0.405, "REMEDIATION WORKLIST", fontsize=15, color=blue, weight="bold")
fig.text(
    0.03,
    0.383,
    "Example open exceptions • Review observed values against expected values before correcting the source.",
    fontsize=10,
    color="#536c79",
)
ax = fig.add_axes([0.03, 0.10, 0.94, 0.26])
ax.axis("off")
s = sorted(
    rows,
    key=lambda x: (
        {"Critical": 0, "High": 1, "Medium": 2}[x["Severity"]],
        x["Owner"],
        x["Record Key"],
    ),
)[:9]
headers = ["Severity", "Owner", "Record", "Validation rule", "Observed", "Expected"]
data = [
    [
        r["Severity"],
        r["Owner"],
        r["Record Key"],
        r["Rule Name"],
        r["Observed Value"],
        r["Expected Value"],
    ]
    for r in s
]
t = ax.table(
    cellText=data,
    colLabels=headers,
    cellLoc="left",
    colLoc="left",
    bbox=[0, 0, 1, 1],
    colWidths=[0.065, 0.18, 0.14, 0.22, 0.13, 0.265],
)
t.auto_set_font_size(False)
t.set_fontsize(9)
for (i, j), cell in t.get_celld().items():
    cell.set_edgecolor("#e1e9ed")
    cell.set_facecolor("#17374a" if i == 0 else ("#f1f6f7" if i % 2 == 0 else "white"))
    cell.get_text().set_color("white" if i == 0 else "#17374a")
    cell.set_height(0.1)
    if i == 0:
        cell.get_text().set_weight("bold")
fig.text(
    0.03,
    0.058,
    "Design preview — not a Tableau rendering. All records, rules and metrics are fictional.",
    color="#536c79",
    fontsize=10,
)
fig.text(
    0.03,
    0.036,
    "A flag identifies a detected exception, not a confirmed defect. A zero does not certify correctness.",
    color="#536c79",
    fontsize=10,
)
fig.savefig(P / "Synthetic_DIM_Preview.png", bbox_inches="tight", pad_inches=0.18)
