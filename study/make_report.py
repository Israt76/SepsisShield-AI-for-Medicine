"""Generate every study table and figure from result files only (no recomputation, no hand-typed numbers).

    python study/make_report.py dev|final
Reads results/study/<cohort>/benchmark.json (and results/study/eicu/*.json, results/study/dev/audit.json
when present). Writes results/study/<cohort>/REPORT.md and figures/*.png.
"""
from __future__ import annotations
import json, sys
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
ORDER = ["sepsisshield_v1", "sepsisshield_v2a", "sepsisshield_v2b", "v1_timeout_matched", "range_only",
         "range_consistency", "robust_z", "isolation_forest", "personal_temporal", "ensemble_disagreement"]
LABEL = {"sepsisshield_v1": "SepsisShield v1 (frozen)", "sepsisshield_v2a": "v2a provenance warn",
         "sepsisshield_v2b": "v2b provenance warn+withhold", "v1_timeout_matched": "v1 + fixed timeout (equal burden)",
         "range_only": "Range checks", "range_consistency": "Range + consistency", "robust_z": "Robust z-score",
         "isolation_forest": "Isolation Forest", "personal_temporal": "Personal temporal",
         "ensemble_disagreement": "Ensemble disagreement"}
INK, INK2, GRID = "#191919", "#666666", "#e5e5e5"
C_REF, C_NEW, C_BASE = "#257de0", "#f47230", "#8c8c8c"


def pct(x):
    return "—" if x is None or x != x else f"{100 * x:.1f}%"


def color(m):
    return C_REF if m == "sepsisshield_v1" else C_NEW if m.startswith("sepsisshield_v2") else C_BASE


def forest(stat, title, path, methods=None):
    ms = [m for m in ORDER if m in stat["methods"] and (methods is None or m in methods)]
    fig, ax = plt.subplots(figsize=(7.2, 0.42 * len(ms) + 1.3), dpi=200)
    for i, m in enumerate(ms[::-1]):
        r = stat["methods"][m]
        ax.plot([100 * r["ci"][0], 100 * r["ci"][1]], [i, i], color=color(m), lw=2, solid_capstyle="round")
        ax.plot(100 * r["rate"], i, "o", ms=8, color=color(m), mec="white", mew=2)
        ax.text(101, i, f"{100 * r['rate']:.1f}%  ({r['count']}/{stat['denominator_hours']})", va="center",
                fontsize=8, color=INK2)
    ax.set_yticks(range(len(ms)), [LABEL[m] for m in ms[::-1]], fontsize=9, color=INK)
    ax.set_xlim(0, 100); ax.set_xlabel("% of hours flagged (95% patient-bootstrap CI)", fontsize=9, color=INK2)
    ax.grid(axis="x", color=GRID, lw=0.8); ax.set_axisbelow(True)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.tick_params(length=0, colors=INK2)
    ax.set_title(title, fontsize=10, color=INK, loc="left")
    fig.tight_layout(); fig.savefig(path, bbox_inches="tight"); plt.close(fig)


def curves(cv, path):
    fig, ax = plt.subplots(figsize=(6.4, 4), dpi=200)
    pal = ["#257de0", "#f47230", "#00b894", "#6a4ce2"]
    for i, (m, r) in enumerate(cv.items()):
        x = [100 * q for q in r["clean_rate"]]
        y = [100 * v for v in r["danger_caught"]]
        ax.plot(x, y, lw=2, color=pal[i % 4], marker="o", ms=4, label=LABEL.get(m, m))
    ax.set_xscale("log"); ax.set_xlabel("% of unmodified hours flagged (log)", fontsize=9, color=INK2)
    ax.set_ylabel("% of danger hours with score above threshold", fontsize=9, color=INK2)
    ax.grid(color=GRID, lw=0.8); ax.legend(frameon=False, fontsize=8)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.set_title("Operating curves of score-based detectors (instantaneous, no persistence)", fontsize=10, loc="left")
    fig.tight_layout(); fig.savefig(path, bbox_inches="tight"); plt.close(fig)


def stat_table(stat, title):
    rows = [f"**{title}** — denominator {stat['denominator_hours']} hours / {stat['denominator_patients']} patients",
            "", "| Method | Rate | Count | 95% CI |", "|---|---|---|---|"]
    for m in ORDER:
        if m in stat["methods"]:
            r = stat["methods"][m]
            rows.append(f"| {LABEL[m]} | {pct(r['rate'])} | {r['count']} | {pct(r['ci'][0])} – {pct(r['ci'][1])} |")
    return "\n".join(rows)


def diff_rows(stat, ref, others, holm=None):
    rows = ["| Comparison | Difference (pp) | 95% CI | p (bootstrap) | p (Holm) |", "|---|---|---|---|---|"]
    for o in others:
        k = f"{ref} - {o}" if f"{ref} - {o}" in stat["diffs"] else f"{o} - {ref}"
        if k not in stat["diffs"]:
            continue
        d = stat["diffs"][k]; s = 1 if k.startswith(ref) else -1
        lo, hi = sorted([s * d["ci"][0], s * d["ci"][1]])
        h = holm.get(k) if holm else None
        rows.append(f"| {LABEL[ref]} − {LABEL[o]} | {100 * s * d['diff']:+.1f} | {100 * lo:+.1f} to {100 * hi:+.1f} | "
                    f"{d['p_boot']:.3f} | {'' if h is None else f'{h:.3f}'} |")
    return "\n".join(rows)


def main(cohort):
    d = ROOT / "results" / "study" / cohort
    fig = d / "figures"; fig.mkdir(parents=True, exist_ok=True)
    b = json.load(open(d / "benchmark.json"))
    P = b["pooled"]; meta = b["meta"]
    md = [f"# Validation study — {cohort} cohort", "",
          f"Protocol {meta['protocol']}" + (f", frozen commit `{meta['frozen_commit']}`" if "frozen_commit" in meta else ""),
          f"Benchmark sample: {meta['bench_cohort']['patients']} patients ({meta['bench_cohort']['septic']} septic), "
          f"{meta['bench_cohort']['hours']} patient-hours. Clean-burden cohort: {meta['clean_cohort']['patients']} patients, "
          f"{meta['clean_cohort']['hours']} hours.", "",
          f"Matched burden (fitted on development clean hours): withhold {pct(meta['matching']['target_withhold'])}, "
          f"flag {pct(meta['matching']['target_flag'])}; fixed-timeout control K = {meta['matching'].get('timeout_K')} h.", ""]
    md += ["## Primary endpoint", "", stat_table(P["attr_flag|danger"], "Danger exposure hours flagged attributably"), "",
           diff_rows(P["attr_flag|danger"], "sepsisshield_v1", [m for m in ORDER[4:]], P["attr_flag|danger"].get("holm")), ""]
    forest(P["attr_flag|danger"], "Alert-changing hours flagged (attributable), blind faults", fig / "primary_forest.png")
    md += ["![primary](figures/primary_forest.png)", ""]
    md += ["## Unmodified-cohort burden", "", "| Method | Flagged /100 h | Withheld /100 h | Useful alerts withheld |", "|---|---|---|---|"]
    for m in ORDER:
        if m in meta["clean_burden"]:
            c = meta["clean_burden"][m]
            md.append(f"| {LABEL[m]} | {c['flags_per_100h']:.2f} | {c['withholds_per_100h']:.2f} | "
                      f"{c['useful_alerts_withheld']}/{c['useful_alert_hours']} ({pct(c['useful_alerts_withheld_rate'])}) |")
    md += ["", "## Amendment 1 — warning persistence", ""]
    for key, title in [("amend1:flag|contaminated", "Feature-contaminated exposure hours flagged (A1-primary)"),
                       ("amend1:attr_flag|danger", "Danger hours flagged attributably"),
                       ("amend1:withhold|danger", "Danger hours withheld")]:
        if key in P:
            md += [stat_table(P[key], title), "",
                   diff_rows(P[key], "sepsisshield_v2a", ["v1_timeout_matched", "sepsisshield_v1"]),
                   diff_rows(P[key], "sepsisshield_v2b", ["sepsisshield_v1"]).split("\n", 2)[-1], ""]
    if "amend1:flag|contaminated" in P:
        forest(P["amend1:flag|contaminated"], "Hours whose model features carry a fault: share flagged",
               fig / "amend1_contaminated.png")
        md += ["![amend1](figures/amend1_contaminated.png)", ""]
    md += ["## Per fault type (exposure scope; attributable flag of danger hours)", "",
           "| Fault | Windows injected | Danger h | " + " | ".join(LABEL[m] for m in ORDER if m in b["per_kind"]["none"]["methods"]) + " |",
           "|---" * (3 + sum(m in b["per_kind"]["none"]["methods"] for m in ORDER)) + "|"]
    for k, r in b["per_kind"].items():
        if k == "none":
            continue
        ms = [m for m in ORDER if m in r["methods"]]
        nd = r["methods"][ms[0]]["exposure"]["n_danger"]
        md.append(f"| {k} | {r['windows_injected']} | {nd} | " +
                  " | ".join(pct(r["methods"][m]["exposure"]["danger_attr_flag_rate"]) for m in ms) + " |")
    nc = b["per_kind"]["none"]["methods"]
    md += ["", "**Negative control** (windows chosen, nothing modified): flag rate of window hours — " +
           ", ".join(f"{LABEL[m]} {pct(nc[m]['exposure']['flag_rate_all'])}" for m in ORDER if m in nc), ""]
    curves(b["curves"], fig / "operating_curves.png")
    md += ["![curves](figures/operating_curves.png)", ""]
    (d / "REPORT.md").write_text("\n".join(md), encoding="utf-8")
    print("wrote", d / "REPORT.md")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "dev")
