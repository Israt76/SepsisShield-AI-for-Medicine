"""Build the AI for Medicine study report from aggregate frozen-run results."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STUDY = ROOT / "results/study"
V1, V2A, V2B = "sepsisshield_v1", "sepsisshield_v2a", "sepsisshield_v2b"


def read(path):
    return json.loads((STUDY / path).read_text(encoding="utf-8"))


def contrast(stat, a, b):
    key = f"{a} - {b}"
    if key in stat["diffs"]:
        d = stat["diffs"][key]
        return d["diff"], *d["ci"]
    d = stat["diffs"][f"{b} - {a}"]
    return -d["diff"], -d["ci"][1], -d["ci"][0]


def interval(d):
    return f"{100*d[0]:+.2f} percentage points (95% CI {100*d[1]:+.2f} to {100*d[2]:+.2f})"


def audit_section(a):
    """Development-cohort audit of the frozen v1 detector (validation split, run before freeze-final)."""
    kinds = ["temp_fahrenheit", "lab_unit_error", "sensor_artifact", "frozen_feed"]
    reason = lambda r: sum(a["A1"][k]["by_first_reason"].get(r, 0) for k in kinds)
    danger = sum(a["A1"][k]["danger_hours"] for k in kinds)
    caught = sum(a["A1"][k]["caught"] for k in kinds)
    rng, pers = reason("range"), reason("persistence_only")
    ff = a["A1"]["frozen_feed"]
    lab = a["A3"]["lab_unit_error"]
    a2 = a["A2"]["clean_rate_identical_hours_ge"]
    a4 = a["A4"]
    return [
        "## Development audit of the earlier benchmark",
        "These analyses used validation patients only and ran before the final freeze. They re-examine the four accidental fault types behind the earlier 95.4% result with the frozen detector.",
        f"The detector flagged {caught:,}/{danger:,} danger hours. For {rng:,} of them a range check fired at that hour. Another {pers:,} were flagged only because a warning from an earlier hour was still active. "
        f"The earlier headline therefore rested mostly on range checks and the six-hour warning window. After lab unit errors, {lab['post_window_danger_silent']}/{lab['post_window_danger_hours_48h']} danger hours in the 48 hours after the fault window carried no warning. This agrees with the code-reading finding, made before any study data were processed, that motivated the provenance variants.",
        f"The frozen-feed rule requires eight identical hours of heart rate, systolic pressure and respiratory rate. On unmodified validation records, three identical hours of all three occurred in {100*a2['3']:.4f}% of hours and four never occurred. The rule flagged {ff['caught']}/{ff['danger_hours']} frozen-feed danger hours. "
        f"The earlier frozen-feed corruption also wrote values into {a['A1']['frozen_feed_fabricated_cells']:,} of {a['A1']['frozen_feed_modified_cells']:,} changed cells that had no recorded measurement. The new fault suite only alters recorded values. A shorter frozen-feed rule was not evaluated, because changing the detector after this audit would require a new frozen evaluation.",
        f"The withholding blood-pressure rule (diastolic at or above systolic, or mean more than 5 mmHg above systolic) fired on {a4['inconsistent_hours']} of {a4['hours']:,} unmodified hours ({a4['dbp_ge_sbp']} and {a4['map_gt_sbp_plus5']} hours by component) and alone explained {100*a4['share_of_LOW_hours_due_to_inconsistency_only']:.1f}% of withheld hours. "
        f"Mean pressure more than 5 mmHg below diastolic, which v1 treats only as a soft warning, appeared in {a4['map_lt_dbp_minus5']} hours. Such combinations are compatible with readings taken at different times or by different devices; the hourly data do not record the device. "
        f"Integrity checks gave identical results for 200 validation patients processed jointly or one at a time, and hour indices were contiguous for all {a['A5']['patients']:,} patients.",
    ]


def main():
    b = read("final/benchmark.json")
    p = b["pooled"]
    m = b["meta"]
    ref = read("dev/benchmark.json")["meta"]["primary_comparator"]
    assert m["primary_comparator"] == ref
    h1 = p["attr_flag|danger"]
    effect = contrast(h1, V1, ref)
    adj = h1["holm"][f"{V1} - {ref}"]
    burden = m["clean_burden"]
    external = read("eicu/external_charted_median.json")
    exrate = external["E1_clean_burden"][V1]["withhold"]
    flip = p["attr_flag|flip"]["methods"][V1]["rate"]
    exflip = external["E2_pooled_attr_flag_given_flip"]["methods"][V1]["rate"]
    h5 = contrast(p["amend1:flag|contaminated"], V2A, "v1_timeout_matched")
    h7 = contrast(p["amend1:withhold|danger"], V2B, V1)
    flag_cost = burden[V2A]["flag_rate"] - burden[V1]["flag_rate"]
    cost1, cost2 = (burden[k]["useful_alerts_withheld_rate"] for k in (V1, V2B))
    evidence = f"Holm bootstrap p = {adj:.3f}" if adj else "No opposite-tail resample in 1,000 draws. The Holm criterion passed"
    hypotheses = [
        ("H1", effect[0] > 0 and adj < .05, f"v1 minus {ref.replace('_',' ')} gave {interval(effect)}. {evidence}. The practical threshold was +5 points."),
        ("H2", contrast(h1, V1, "range_only")[0] > 0, f"v1 minus range checks: {interval(contrast(h1, V1, 'range_only'))}. Their natural flag burdens were {100*burden[V1]['flag_rate']:.2f} and {100*burden['range_only']['flag_rate']:.2f} per 100 h."),
        ("H3", exrate["rate"] <= .0092, f"{exrate['count']:,}/{exrate['hours']:,} unmodified eICU hours withheld ({100*exrate['rate']:.2f}%). Pre-specified cap 0.92%."),
        ("H4", abs(exflip-flip) <= .10, f"Attributable flip coverage was {100*exflip:.1f}% on eICU and {100*flip:.1f}% on PhysioNet. Tolerance ±10 points."),
        ("H5", h5[1] > 0, f"v2a minus the {m['matching']['timeout_K']}-hour fixed timeout on feature-contaminated hours: {interval(h5)}."),
        ("H6", flag_cost <= .05 and cost2 <= 2*cost1, f"Additional v2a flags per 100 h: {100*flag_cost:.2f} (cap 5). Useful alert hours withheld: v2b {burden[V2B]['useful_alerts_withheld']}/{burden[V2B]['useful_alert_hours']}, v1 {burden[V1]['useful_alerts_withheld']}/{burden[V1]['useful_alert_hours']} (cap twice v1)."),
        ("H7", h7[1] > 0, f"v2b minus v1 on danger hours withheld: {interval(h7)}."),
    ]
    n = h1["denominator_hours"]
    rows = [
        "# When does an ICU data warning earn its burden?",
        "## SepsisShield validation study · AI for Medicine 2026",
        f"The reference detector newly flagged {h1['methods'][V1]['count']:,}/{n:,} simulated-fault danger hours ({100*h1['methods'][V1]['rate']:.1f}%). The strongest validation-selected score baseline, {ref}, newly flagged {h1['methods'][ref]['count']:,}/{n:,} ({100*h1['methods'][ref]['rate']:.1f}%). The paired difference was {interval(effect)}.",
        "## What was measured",
        f"The final stress sample contained {m['bench_cohort']['patients']:,} stays, including {m['bench_cohort']['septic']} labeled septic. Eight simulated mechanisms modified recorded measurements. Exposure extended 24 hours beyond the last change. A danger hour required an alert suppressed inside the useful window or created outside it. Attributable flags had to be absent at the same hour on the original record. Overlapping hours across fault scenarios are repeated observations clustered by patient.",
        "Four score baselines matched the reference warning and withholding burdens on development data. Two rule baselines retained their natural burden. The fixed timeout matched the provenance variant's development warning burden. Paired intervals use 1,000 patient resamples. H1 uses Holm adjustment across six comparisons. H5–H7 are pre-specified amendment analyses without multiplicity adjustment. A bootstrap p printed as zero means no resample in the opposite tail.",
        "## Pre-specified decisions",
        "| Hypothesis | Decision | Measurement |\n|---|---|---|\n" + "\n".join(f"| {k} | {'Supported' if ok else 'Criterion missed'} | {value} |" for k,ok,value in hypotheses),
        "## Where the advantage ends",
        f"V1 left {n-h1['methods'][V1]['count']:,} danger hours without a new flag. Coverage depended on the fault. On wrong-patient errors, the personal temporal detector flagged more danger hours than v1. Stale feeds, gradual drift and stuck channels often passed silently. Unmodified records can already contain errors.",
        f"V1 flagged {100*b['per_kind']['none']['methods'][V1]['exposure']['flag_rate_all']:.2f}% of unchanged control windows versus {100*burden[V1]['flag_rate']:.2f}% of all unmodified hours. Neither the twofold control limit nor the rule against an inferior pooled comparison was triggered. Burden matching was approximate. The final provenance and timeout policies flagged {100*burden[V2A]['flag_rate']:.2f} and {100*burden['v1_timeout_matched']['flag_rate']:.2f} hours per 100.",
        *audit_section(read("dev/audit.json")),
        "## External transfer",
        "The eICU demo has no sepsis endpoint in this study. The table measures warning workload and responses to injected errors. Alert frequency is descriptive. Repeated ICU stays are clustered by patient for intervals. Hospital ID counts are distinct recorded identifiers, not verified physical sites. The official [demo description](https://physionet.org/content/eicu-crd-demo/2.0.1/) specifies 20 source hospitals; the discrepancy is unresolved.",
    ]
    table = ["| Source and aggregation | Stays | Hospital IDs | Hours | v1 flags /100 h | v1 withheld /100 h (95% CI) | Attributable flags / flips | Alert hours /100 h |", "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for variant in ("charted_median", "monitor_median", "charted_last"):
        ext = read(f"eicu/external_{variant}.json")
        c, rates = ext["cohort"], ext["E1_clean_burden"][V1]
        w, f = rates["withhold"], ext["E2_pooled_attr_flag_given_flip"]
        table.append(f"| {variant.replace('_',' ')} | {c['stays']} | {c['hospitals']} | {c['hours']:,} | {100*rates['flag']['rate']:.2f} | {100*w['rate']:.2f} ({100*w['ci'][0]:.2f}–{100*w['ci'][1]:.2f}) | {f['methods'][V1]['count']:,}/{f['denominator_hours']:,} | {ext['E3_descriptive']['alert_hours_per_100']:.2f} |")
    ecost = external["E1_clean_burden"]
    ext_effect = contrast(external["E2_pooled_flag_given_contamination"], V2A, "v1_timeout_matched")
    rows += ["\n".join(table),
             f"On charted medians the provenance contrast was {interval(ext_effect)}. Flag burdens diverged to {100*ecost[V2A]['flag']['rate']:.2f} versus {100*ecost['v1_timeout_matched']['flag']['rate']:.2f} per 100 h, which limits interpretation as a comparison at equal workload.",
             "## Interpretation and limits",
             "The PhysioNet test cohort informed earlier detector design. Fifty-two demo patients also informed the exposure definition. The independent database tests transfer of workload and synthetic-fault response. The natural frequency of these faults, review time, adverse events, and effects on clinicians or patients remain unknown. Withholding a useful warning can delay review. A normal-looking chart can still contain a plausible wrong value.",
             "The endpoint uses the Challenge label convention. For patients already positive at the first observation, actual clinical onset is left-censored. The original timing error and its correction were documented before the full development and final evaluations.",
             "[Complete internal counts, burdens, contrasts and fault breakdown](../results/study/final/REPORT.md) · [External aggregate outputs](../results/study/eicu) · [Protocol](../PROTOCOL.md) · [Timing amendment](../TIMING_AMENDMENT.md) · [Run log](../results/study/RUNLOG.md)",
             "Contains information from the [eICU Collaborative Research Database Demo 2.0.1](https://physionet.org/content/eicu-crd-demo/2.0.1/) under the [Open Database License](https://physionet.org/files/eicu-crd-demo/2.0.1/LICENSE.txt). PhysioNet/CinC Challenge 2019 data are available under CC BY 4.0.",
             f"Frozen evaluation commit: `{m['frozen_commit']}`. Regenerate with `python tools/report/study_summary.py`."]
    (ROOT / "docs/validation_study.md").write_text("\n\n".join(rows)+"\n", encoding="utf-8")


if __name__ == "__main__":
    main()
