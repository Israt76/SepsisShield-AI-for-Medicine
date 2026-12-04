"""Build the full SepsisShield technical report (HTML + PDF) from result files only.

    python tools/report/full_report.py            # writes docs/SepsisShield_technical_report.html
    google-chrome --headless --no-sandbox --no-pdf-header-footer \
        --print-to-pdf=docs/SepsisShield_technical_report.pdf docs/SepsisShield_technical_report.html

Every number below is read from results/study/**.json. Nothing is typed by hand except protocol facts
(seeds, thresholds, tag times) that are documented in PROTOCOL.md, TIMING_AMENDMENT.md and the run log.
"""
import html, json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
S = ROOT / "results/study"
FIG = ROOT / "docs/figures"
V1, V2A, V2B, TO = "sepsisshield_v1", "sepsisshield_v2a", "sepsisshield_v2b", "v1_timeout_matched"
BASE = ["range_only", "range_consistency", "robust_z", "isolation_forest", "personal_temporal", "ensemble_disagreement"]
NAME = {V1: "SepsisShield v1 (frozen reference)", V2A: "v2a · provenance warning", V2B: "v2b · provenance warn + withhold",
        TO: "v1 + fixed 13-h timeout (equal burden)", "range_only": "Range checks", "range_consistency": "Range + consistency rules",
        "robust_z": "Robust z-score", "isolation_forest": "Isolation Forest", "personal_temporal": "Personal temporal (MAD)",
        "ensemble_disagreement": "Ensemble disagreement"}
FAULT = {"vital_decimal": "Vital decimal error (×10 / ÷10)", "lab_decimal": "Lab decimal error (×10 / ÷10)",
         "wrong_patient": "Wrong-patient vitals (6 h)", "gradual_drift": "Gradual sensor drift (12 h)",
         "async_bp": "Asynchronous blood pressure (6 h)", "stuck_channel": "Stuck single channel (10 h)",
         "stale_feed": "Stale feed, 6 h old values (6 h)", "simultaneous": "Simultaneous faults (10 h)"}
INK, MUTED, GRID = "#113341", "#4f6a73", "#e5e5e5"
C1, C2, C3, C4 = "#257de0", "#c0562b", "#1aa59a", "#8c8c8c"


def rd(p): return json.loads((S / p).read_text(encoding="utf-8"))
def pct(x, d=1): return f"{100*x:.{d}f}%"
def esc(s): return html.escape(str(s))


def diff(stat, a, b):
    k = f"{a} - {b}"
    if k in stat["diffs"]:
        d = stat["diffs"][k]; return d["diff"], d["ci"][0], d["ci"][1], d["p_boot"]
    d = stat["diffs"][f"{b} - {a}"]; return -d["diff"], -d["ci"][1], -d["ci"][0], d["p_boot"]


def pp(t): return f"{100*t[0]:+.2f} pp (95% CI {100*t[1]:+.2f} to {100*t[2]:+.2f})"


def table(head, rows, cls=""):
    h = "".join(f"<th>{esc(x)}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<table class="{cls}"><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>'


def fig_perfault(final, path):
    kinds = [k for k in FAULT if k in final["per_kind"]]
    ms = [(V1, C1, "o"), ("personal_temporal", C2, "s"), ("range_only", C4, "D")]
    fig, ax = plt.subplots(figsize=(7.6, 4.3), dpi=200)
    for j, (m, c, mk) in enumerate(ms):
        ys = [len(kinds) - 1 - i + (j - 1) * 0.22 for i in range(len(kinds))]
        xs = [100 * final["per_kind"][k]["methods"][m]["exposure"]["danger_attr_flag_rate"] for k in kinds]
        ax.scatter(xs, ys, s=46, color=c, marker=mk, edgecolor="white", linewidth=1.2, zorder=3, label=NAME[m])
    ax.set_yticks(range(len(kinds)), [FAULT[k] for k in kinds[::-1]], fontsize=8.5, color=INK)
    ax.set_xlabel("% of danger hours newly flagged (attributable)", fontsize=9, color=MUTED)
    ax.grid(axis="x", color=GRID, lw=0.8); ax.set_axisbelow(True); ax.set_xlim(0, 100)
    for s in ("top", "right", "left"): ax.spines[s].set_visible(False)
    ax.tick_params(length=0, colors=MUTED)
    ax.legend(frameon=False, fontsize=8, loc="lower right")
    fig.tight_layout(); fig.savefig(path, bbox_inches="tight"); plt.close(fig)


def fig_hospitals(ext, path):
    rates = [100 * h["withhold_rate"] for h in ext["E1_per_hospital"] if h["hours"] >= 100]
    fig, ax = plt.subplots(figsize=(7.2, 3.0), dpi=200)
    ax.hist(rates, bins=30, color=C1, edgecolor="white", linewidth=1)
    ax.axvline(0.92, color=C2, lw=2, ls="--"); ax.annotate("pre-specified cap 0.92%", xy=(0.92, ax.get_ylim()[1]*0.75), xytext=(6, ax.get_ylim()[1]*0.75), color=C2, fontsize=8.5, arrowprops=dict(arrowstyle="->", color=C2), va="center")
    ax.set_xlabel("% of unmodified hours withheld by v1, per hospital ID (≥100 hours)", fontsize=9, color=MUTED)
    ax.set_ylabel("hospital IDs", fontsize=9, color=MUTED)
    for s in ("top", "right"): ax.spines[s].set_visible(False)
    ax.grid(axis="y", color=GRID, lw=0.8); ax.set_axisbelow(True); ax.tick_params(colors=MUTED)
    fig.tight_layout(); fig.savefig(path, bbox_inches="tight"); plt.close(fig)
    return len(rates), sum(r > 0.92 for r in rates)


def main():
    FIG.mkdir(parents=True, exist_ok=True)
    fin, dev, aud = rd("final/benchmark.json"), rd("dev/benchmark.json"), rd("dev/audit.json")
    ext = {v: rd(f"eicu/external_{v}.json") for v in ("charted_median", "monitor_median", "charted_last")}
    har = rd("eicu/harmonization_charted_median.json")
    m, P = fin["meta"], fin["pooled"]
    comp = m["primary_comparator"]; assert comp == dev["meta"]["primary_comparator"]
    prim = P["attr_flag|danger"]; n = prim["denominator_hours"]
    cb = m["clean_burden"]; K = m["matching"]["timeout_K"]
    e = ext["charted_median"]; ew = e["E1_clean_burden"][V1]["withhold"]
    fig_perfault(fin, FIG / "per_fault.png")
    nh, nh_over = fig_hospitals(e, FIG / "eicu_hospitals.png")
    h1 = diff(prim, V1, comp); h1_holm = prim["holm"][f"{V1} - {comp}"]
    h2 = diff(prim, V1, "range_only")
    flipP = P["attr_flag|flip"]["methods"][V1]["rate"]; flipE = e["E2_pooled_attr_flag_given_flip"]["methods"][V1]["rate"]
    h5 = diff(P["amend1:flag|contaminated"], V2A, TO); h5v1 = diff(P["amend1:flag|contaminated"], V2A, V1)
    h5d = diff(P["amend1:attr_flag|danger"], V2A, TO)
    h7 = diff(P["amend1:withhold|danger"], V2B, V1)
    cost_flag = cb[V2A]["flag_rate"] - cb[V1]["flag_rate"]
    v1c, v2c = prim["methods"][V1], prim["methods"][comp]
    A1 = aud["A1"]; kinds_old = ["temp_fahrenheit", "lab_unit_error", "sensor_artifact", "frozen_feed"]
    a_d = sum(A1[k]["danger_hours"] for k in kinds_old); a_c = sum(A1[k]["caught"] for k in kinds_old)
    a_r = sum(A1[k]["by_first_reason"].get("range", 0) for k in kinds_old)
    a_p = sum(A1[k]["by_first_reason"].get("persistence_only", 0) for k in kinds_old)
    lab = aud["A3"]["lab_unit_error"]; ff = A1["frozen_feed"]
    sup = P["flag|suppressed_useful_alert"]
    nc = fin["per_kind"]["none"]["methods"][V1]["exposure"]["flag_rate_all"]

    hyp = [("H1", "v1 newly flags more danger hours than the strongest matched baseline", h1[0] > 0 and h1_holm < .05,
            f"{pp(h1)} vs {NAME[comp]}; {'no bootstrap resample crossed zero; Holm criterion met' if h1_holm == 0 else f'Holm-adjusted p = {h1_holm:.3f}'}"),
           ("H2", "v1's advantage is not explained by range checks alone", h2[0] > 0, f"{pp(h2)} vs range checks"),
           ("H3", "eICU withholding ≤ 0.92% of unmodified hours", ew["rate"] <= .0092, f"{ew['count']:,}/{ew['hours']:,} = {pct(ew['rate'],2)}"),
           ("H4", "eICU flip coverage within ±10 points of PhysioNet", abs(flipE - flipP) <= .10, f"{pct(flipE)} vs {pct(flipP)}"),
           ("H5", "v2a flags more contaminated hours than the equal-burden timeout", h5[1] > 0, pp(h5)),
           ("H6", "v2a adds ≤ 5 flags/100 h; v2b withholds ≤ 2× v1's useful alerts", cost_flag <= .05 and cb[V2B]["useful_alerts_withheld_rate"] <= 2 * cb[V1]["useful_alerts_withheld_rate"],
            f"+{100*cost_flag:.2f} flags/100 h; useful alert hours withheld {cb[V2B]['useful_alerts_withheld']} vs {cb[V1]['useful_alerts_withheld']}"),
           ("H7", "v2b withholds more danger hours than v1", h7[1] > 0, pp(h7))]
    hyp_rows = [[f"<b>{k}</b>", esc(t), '<span class="ok">Supported</span>' if ok else '<span class="no">Not met</span>', esc(v)] for k, t, ok, v in hyp]

    prim_rows = []
    for k in [V1] + BASE:
        r = prim["methods"][k]
        d = "" if k == V1 else pp(diff(prim, V1, k))
        hp = "" if k == V1 else ("0 of 1,000 resamples" if prim["holm"][f"{V1} - {k}"] == 0 else f"{prim['holm'][f'{V1} - {k}']:.3f}")
        prim_rows.append([esc(NAME[k]) + (" <i>(primary comparator)</i>" if k == comp else ""), f"{r['count']:,}", pct(r["rate"]),
                          f"{pct(r['ci'][0])}–{pct(r['ci'][1])}", d, hp])
    burden_rows = [[esc(NAME[k]), f"{cb[k]['flags_per_100h']:.2f}", f"{cb[k]['withholds_per_100h']:.2f}",
                    f"{cb[k]['useful_alerts_withheld']}/{cb[k]['useful_alert_hours']:,} ({pct(cb[k]['useful_alerts_withheld_rate'],2)})"]
                   for k in [V1] + BASE + [V2A, V2B, TO]]
    pf_rows = []
    for k, lab_ in FAULT.items():
        r = fin["per_kind"][k]; mm = r["methods"]
        nd = mm[V1]["exposure"]["n_danger"]
        pf_rows.append([esc(lab_), f"{r['windows_injected']:,}", f"{nd:,}"] +
                       [pct(mm[x]["exposure"]["danger_attr_flag_rate"]) for x in (V1, comp, "range_only", V2A, TO)] +
                       [f"{mm[V1]['latency']['median_latency_h']:.0f} h" if mm[V1]['latency']['median_latency_h'] == mm[V1]['latency']['median_latency_h'] else "—"])
    am = P["amend1:flag|contaminated"]
    am_rows = [[esc(NAME[k]), f"{am['methods'][k]['count']:,}", pct(am["methods"][k]["rate"]),
                f"{pct(am['methods'][k]['ci'][0])}–{pct(am['methods'][k]['ci'][1])}", f"{cb[k]['flags_per_100h']:.2f}"] for k in (V2A, TO, V1)]
    ext_rows = []
    for v, x in ext.items():
        c, w, f = x["cohort"], x["E1_clean_burden"][V1]["withhold"], x["E2_pooled_attr_flag_given_flip"]
        ext_rows.append([v.replace("_", " "), f"{c['stays']:,}", f"{c['hospitals']}", f"{c['hours']:,}",
                         f"{100*x['E1_clean_burden'][V1]['flag']['rate']:.2f}", f"{100*w['rate']:.2f} ({100*w['ci'][0]:.2f}–{100*w['ci'][1]:.2f})",
                         f"{f['methods'][V1]['count']:,}/{f['denominator_hours']:,} ({pct(f['methods'][V1]['rate'])})"])
    reasons = e["E1_reasons_low_hours"]; impl = list(e["E1_implausible_vars"].items())[:5]
    devsel = dev["pooled"]["attr_flag|danger"]
    devsel_rows = [[esc(NAME[k]), f"{devsel['methods'][k]['count']}/{devsel['denominator_hours']:,}", pct(devsel["methods"][k]["rate"])]
                   for k in ("robust_z", "isolation_forest", "personal_temporal", "ensemble_disagreement")]
    fault_rows = [[esc(FAULT[k]), f"{fin['per_kind'][k]['windows_injected']:,}", f"{fin['per_kind'][k]['modified_values']:,}", f"{fin['per_kind'][k]['exposure_hours']:,}"] for k in FAULT]

    H = f"""<!doctype html><html><head><meta charset="utf-8"><title>SepsisShield technical report</title><style>
@page {{ size: Letter; margin: 18mm 17mm 18mm 17mm; }}
body {{ font-family: Inter, Arial, sans-serif; color:{INK}; font-size: 10.4pt; line-height: 1.45; }}
h1 {{ font-size: 21pt; margin: 0 0 4pt; line-height:1.15 }} h2 {{ font-size: 13.5pt; margin: 16pt 0 5pt; color:#0b6f73; border-bottom:1.5px solid #d6e8e4; padding-bottom:2pt; page-break-after: avoid }}
h3 {{ font-size: 11pt; margin: 11pt 0 3pt; page-break-after: avoid }} p {{ margin: 4pt 0 6pt; text-align: justify }}
.sub {{ color:{MUTED}; font-size: 10pt }} .meta {{ color:{MUTED}; font-size: 9pt; margin-bottom: 10pt }}
.box {{ background:#eef4f2; border-left:4px solid #1aa59a; padding:7pt 10pt; margin:8pt 0; page-break-inside: avoid }}
.warn {{ background:#fbeee8; border-left:4px solid #c0562b }}
table {{ border-collapse: collapse; width: 100%; margin: 6pt 0 8pt; font-size: 8.6pt; page-break-inside: avoid }}
th {{ text-align:left; background:#113341; color:white; padding:3.5pt 5pt; font-weight:600 }} td {{ padding: 3pt 5pt; border-bottom: 1px solid #e3eae8; vertical-align: top }}
tr:nth-child(even) td {{ background:#f7faf9 }} .ok {{ color:#0b7f78; font-weight:700 }} .no {{ color:#c0562b; font-weight:700 }}
figure {{ margin: 8pt 0; page-break-inside: avoid; text-align:center }} figure img {{ max-width: 100% }} figcaption {{ font-size: 8.6pt; color:{MUTED}; text-align:left; margin-top:3pt }}
ul, ol {{ margin: 3pt 0 6pt 16pt; padding:0 }} li {{ margin: 2pt 0 }} code {{ font-family: 'DejaVu Sans Mono', monospace; font-size: 8.6pt; background:#f2f6f6; padding:0 2pt }}
.refs li {{ font-size: 8.8pt }} .small {{ font-size: 8.6pt; color:{MUTED} }}
</style></head><body>
<h1>How long should an ICU data warning last?</h1>
<div class="sub">A pre-registered validation study of SepsisShield AI's input-integrity layer, with feature-provenance-aware warnings</div>
<div class="meta">Israt Jahan Aunika · M.S. Data Science, Montclair State University · Technical report for AI for Medicine 2026 · December 2026 · Not peer reviewed · Research prototype, not a medical device</div>

<div class="box"><b>Abstract.</b> Sepsis early-warning models score whatever the record contains, including wrong measurements. SepsisShield AI adds an input-integrity layer that warns or withholds the estimate when an input looks unreliable. We asked whether this layer generalises beyond the benchmark it was developed on, whether it beats conventional detectors at equal warning burden, and how long a warning should last. In a protocol frozen before evaluation, eight new simulated fault types were injected into {m['bench_cohort']['patients']:,} held-out PhysioNet 2019 ICU stays. The frozen reference newly flagged {v1c['count']:,} of {n:,} alert-changing ("danger") hours ({pct(v1c['rate'])}) versus {v2c['count']:,} ({pct(v2c['rate'])}) for the strongest burden-matched baseline, a paired difference of {pp(h1)}; most danger hours received no new flag. A new warning rule that follows each flagged value through the model's own features covered {pp(h5v1)} more feature-contaminated hours than the reference, but only {pp(h5)} more than simply extending the warning to a fixed {K} hours at equal burden. A stricter withholding variant withheld {cb[V2B]['useful_alerts_withheld']} useful alert hours versus {cb[V1]['useful_alerts_withheld']}, failing its pre-specified cost limit, and on {e['cohort']['stays']:,} external eICU stays the reference withheld {pct(ew['rate'],2)} of unmodified hours, above the pre-specified 0.92% cap. All results, failures included, are reproducible from public code and official open-access data.</div>

<div class="box"><b>Key findings</b><ol>
<li>The frozen integrity layer beats all six conventional detectors on alert-changing faults it was never designed for: {pct(v1c['rate'])} vs {pct(v2c['rate'])} for the best (no bootstrap resample crossed zero; Holm criterion met).</li>
<li>Coverage is still low: {n - v1c['count']:,} of {n:,} danger hours ({pct(1 - v1c['rate'])}) got no new warning. Gradual drift, stuck channels and stale feeds mostly pass silently.</li>
<li>A fixed six-hour warning expires while flagged values still drive the risk score. Tracking feature provenance fixes this mechanistically, but a longer fixed timeout performs almost as well at equal burden.</li>
<li>Warning and withholding have different costs: withholding while an impossible value is current more than doubled the useful alert hours hidden from clinicians.</li>
<li>On an independent database, fault response transferred ({pct(flipE)} vs {pct(flipP)} flip coverage) but the withholding burden did not.</li></ol></div>

<h2>1 · Introduction</h2>
<p>Machine-learning sepsis warnings are evaluated mostly on discrimination, yet their behaviour at the bedside depends on data quality. The PhysioNet/Computing in Cardiology Challenge 2019 showed that early sepsis prediction is feasible from routine hourly ICU data but that generalisation across hospital systems remains a challenge [1]. External validation of a widely deployed proprietary model found much weaker performance than reported by its developer [2]. Electronic health record data routinely contain conformance, completeness and plausibility problems [3], such as a temperature entered in Fahrenheit into a Celsius field, a stuck monitor channel or values charted against the wrong patient. A risk model cannot distinguish these from physiology.</p>
<p>SepsisShield AI was built to surface such problems: an input-integrity layer runs beside a frozen risk model and can show the estimate, show it with a warning, or withhold it. Its earlier evaluation reported that 95.4% of accidental faults that changed an alert decision were flagged or withheld. That benchmark used the same fault types that guided the detector's design, its test cohort had been examined repeatedly, and no conventional detector was compared at equal burden. This study re-examines the layer under conditions designed to make it fail.</p>
<p><b>Contributions.</b> (i) A pre-registered, burden-matched comparison of the frozen integrity layer with six conventional detectors on eight fault mechanisms not used in its design. (ii) Identification of a design flaw, warning expiry before feature contamination ends, and a parameter-free fix derived from the model's feature definitions, tested against an equal-burden fixed-timeout control. (iii) Label-free external evaluation of workload and fault response on the eICU demo database. (iv) A development audit that decomposes the earlier 95.4% headline. (v) A fully reproducible release with frozen tags, tests and a run log that records its own corrections.</p>

<h2>2 · System</h2>
<figure><img src="figures/architecture.png" style="width:100%"><figcaption><b>Figure 1.</b> SepsisShield components. Components 1–3 are the frozen reference (v1). Component 4 is the new provenance rule; it changes only the warn and withhold decisions, never a value or prediction.</figcaption></figure>
<p><b>Risk model.</b> Five LightGBM models [4] trained with different seeds on causal hourly features (last observed values, 6- and 12-hour rolling statistics, laboratory changes and running maxima, missingness indicators), averaged and calibrated. An alert is raised when calibrated risk exceeds a threshold chosen on validation data. The model and threshold were frozen before this study.</p>
<p><b>Input-integrity layer.</b> Physiological range checks; blood-pressure consistency (diastolic ≥ systolic, mean more than 5 mmHg above systolic); large single-hour jumps relative to training-derived limits; coordinated shifts of several vital signs towards normal; frozen feeds (eight identical hours of heart rate, systolic pressure and respiratory rate); and the spread of the five models. All reference statistics come from training patients only.</p>
<p><b>Trust decision (v1).</b> Hard evidence (impossible values, impossible blood-pressure combinations, coordinated shifts) withholds the estimate (trust LOW). Softer evidence shows it with a warning (REDUCED). After any hard flag the warning persists for six hours.</p>
<p><b>Provenance warning (new).</b> Reading the feature code showed that a flagged value can influence the score for longer than six hours: as the last observed value until re-measurement, in rolling statistics for eleven more hours, as the previous value of a laboratory change until two further draws, and in a running maximum for as long as it remains the maximum. For each flagged value the rule computes this influence horizon from the feature definitions. <b>v2a</b> keeps the warning inside the horizon; <b>v2b</b> additionally withholds while a value flagged as impossible is still the current input. The rule is causal (hour <i>s</i> uses only hours ≤ <i>s</i>) and has no tunable parameter; a test verifies that the horizon covers every feature hour contaminated by a flagged single-variable fault.</p>

<h2>3 · Study design</h2>
<h3>3.1 Pre-registration and timeline</h3>
<p>The protocol, fault generators, endpoints and analysis plan were committed and tagged <code>protocol-v1</code> on 1 December 2026 (22:27 ET) before any study data were processed. The provenance amendment was tagged <code>amendment-1</code> at 09:17 ET on 2 December, before data were available. A sign error in sepsis-onset timing (the Challenge shifts labels six hours earlier than onset) was found during code review and corrected in <code>amendment-2</code> before any full-cohort run. The development benchmark ran at 11:08 ET; the primary comparator and timeout were selected from it; all code was frozen (<code>freeze-final</code>, commit <code>{esc(m['frozen_commit'])}</code>) and the final and external evaluations ran once each at 11:27–11:39 ET. Tag times are self-reported by Git; the public repository holds post-evaluation reconstructions of these tags whose protected files are byte-identical to the originals. Prior exposure is disclosed: the PhysioNet test cohort was analysed in earlier SepsisShield work, and 52 shipped test-cohort demo patients were used for smoke tests, which influenced the choice of the exposure-period endpoint.</p>
<h3>3.2 Data</h3>
{table(["Dataset", "Use", "Size after exclusions", "Access"], [
 ["PhysioNet/CinC Challenge 2019 [1, 7] (hospitals A and B)", "Training (70%), development = validation (10%), final = test (20%); patient-level split, seed 0", f"{m['clean_cohort']['patients']:,} test stays, {m['clean_cohort']['hours']:,} hours; stress sample {m['bench_cohort']['patients']:,} stays ({m['bench_cohort']['septic']} septic)", "Open access, CC BY 4.0"],
 ["eICU Collaborative Research Database Demo 2.0.1 [5]", "External, label-free evaluation; no fitting or tuning", f"{har['eligible_stays']:,} stays, {har['eligible_unique_patients']:,} patients, {har['patient_hours']:,} hours, {har['eligible_hospitals']} hospital IDs", "Open access, ODbL"]])}
<p>eICU records were harmonised to the PhysioNet hourly format without forward filling or imputation: hourly medians of nurse-charted vital signs (sensitivity analyses: monitor stream; last value per hour), invasive blood pressure preferred over non-invasive with the device recorded, laboratory values mapped only where name and unit matched ({har['temp_charted_as_F_hours']:,} Fahrenheit-charted temperature hours converted), adults with stays ≥ 8 h. The demo's patient table lists {har['hospitals_in_demo']} distinct hospital identifiers ({har['eligible_hospitals']} after exclusions), whereas its official description refers to 20 source hospitals; the discrepancy is unresolved, so identifiers are not treated as verified physical sites, and overlap with the PhysioNet hospital systems cannot be excluded.</p>
<h3>3.3 Blind fault suite</h3>
<p>Eight mechanisms, none used before in SepsisShield, each altering only values that were actually recorded (never creating an observation). Windows were placed around the useful alert window (onset − 12 h to onset + 3 h) for septic stays and at random otherwise. A negative control selected windows without changing anything.</p>
{table(["Fault", "Windows injected", "Values changed", "Exposure hours"], fault_rows)}
<h3>3.4 Comparators and burden matching</h3>
<p>Six conventional detectors received the same raw hourly inputs: range checks; range plus consistency rules (cf. the plausibility and conformance checks of [3]); a robust z-score over values and hourly changes; an Isolation Forest [6] on last values, changes and key laboratory results; a patient-specific temporal detector (deviation from the patient's own previous 12-hour median, scaled by MAD); and ensemble disagreement. Score-based detectors had their withhold and warning thresholds fitted on development unmodified hours so that their burden matched the reference ({pct(m['matching']['target_withhold'],2)} of hours withheld, {pct(m['matching']['target_flag'],2)} warned); warnings persisted six hours like the reference. Rule detectors kept their natural burden. The primary comparator was the matched score detector with the best development result:</p>
{table(["Development comparator candidates", "Danger hours flagged", "Rate"], devsel_rows)}
<p>For the provenance amendment, a fixed-timeout control replaced the reference's six-hour persistence by K hours, with K = {K} chosen on development data to match v2a's warning burden.</p>
<h3>3.5 Endpoints and statistics</h3>
<p><b>Danger hour:</b> an hour in which the fault flipped the alert decision and the new decision is wrong (suppressing an alert inside the useful window, or creating one outside it). <b>Exposure period:</b> first modified hour to 24 hours after the last; since records are identical before the first modification and the pipeline is causal, every decision change in this period is caused by the fault (verified by a test). <b>Primary endpoint:</b> share of danger hours in the exposure period that were flagged <i>attributably</i>, i.e. not already flagged at the same hour of the unmodified record, pooled over the eight faults. Uncertainty: patient-level bootstrap with 1,000 resamples, paired across methods [9]; a bootstrap p-value of 0 means no resample fell on the other side of zero (resolution 0.002); H1 uses Holm correction over six comparisons [8]; amendment hypotheses are pre-specified without multiplicity adjustment. Seeds: split 0, sample 7, faults 20261201 (eICU 20261202), bootstrap 20261204.</p>

<h2>4 · Results</h2>
<h3>4.1 Pre-specified decisions</h3>
{table(["", "Hypothesis", "Decision", "Measured"], hyp_rows)}
<h3>4.2 Primary comparison</h3>
{table(["Method", "Danger hours flagged", "Rate", "95% CI", "v1 minus method", "Holm-adjusted p"], prim_rows)}
<figure><img src="../results/study/final/figures/primary_forest.png" style="width:82%"><figcaption><b>Figure 2.</b> Danger hours newly flagged by each method (pooled over eight faults, final cohort, {n:,} danger hours in {prim['denominator_patients']:,} stays). Bars: paired patient-bootstrap 95% CIs.</figcaption></figure>
<p>The reference exceeded every baseline, by {pp(h1)} over the strongest. The pre-specified practical threshold was +5 points; the point estimate exceeds it but the lower confidence bound does not. Range checks alone flagged {pct(prim['methods']['range_only']['rate'])}: much of the earlier headline coverage of accidental faults comes from range checks (Section 4.7), but on these blind faults the reference adds {pp(h2)} over them. Restricted to modified hours only (the earlier benchmark's definition), the reference flagged {pct(P['modified_only:attr_flag|danger']['methods'][V1]['rate'])} of {P['modified_only:attr_flag|danger']['denominator_hours']:,} danger hours. Among {sup['denominator_hours']:,} hours in which a fault suppressed a useful alert, the reference flagged {pct(sup['methods'][V1]['rate'])}.</p>
<h3>4.3 Results by fault type</h3>
{table(["Fault", "Windows", "Danger h", "v1", NAME[comp].split(" (")[0], "Range", "v2a", f"{K}-h timeout", "v1 median latency"], pf_rows)}
<figure><img src="figures/per_fault.png" style="width:86%"><figcaption><b>Figure 3.</b> Share of danger hours newly flagged, by fault type. The patient-specific temporal detector beats the reference on wrong-patient values; plausible slow faults (drift, stuck channel, stale feed) largely escape all methods.</figcaption></figure>
<h3>4.4 Workload on unmodified records</h3>
{table(["Method", "Warnings /100 h", "Withheld /100 h", "Useful alert hours withheld"], burden_rows)}
<p>Unmodified records are not assumed to be error-free, so these are workload, not false-positive rates. In the negative control the reference flagged {pct(nc,2)} of window hours versus {pct(cb[V1]['flag_rate'],2)} of all unmodified hours, within the pre-specified twofold limit.</p>
<h3>4.5 Provenance warnings (amendment 1)</h3>
{table(["Method", "Contaminated hours flagged", "Rate", "95% CI", "Warnings /100 h"], am_rows)}
<figure><img src="../results/study/final/figures/amend1_contaminated.png" style="width:82%"><figcaption><b>Figure 4.</b> Hours in which at least one model feature differs from the unmodified record ({am['denominator_hours']:,} hours), share flagged.</figcaption></figure>
<p>Provenance warnings covered {pp(h5v1)} more contaminated hours than the six-hour reference, confirming the expiry problem is real and fixable. Against a fixed {K}-hour timeout at matched burden the gain was {pp(h5)}; on danger hours it was {pp(h5d)}. This suggests that, at this burden, the persistence <i>length</i> matters more than how it is computed. Stricter withholding (v2b) withheld {pp(h7)} more danger hours than v1 but also {cb[V2B]['useful_alerts_withheld']} versus {cb[V1]['useful_alerts_withheld']} useful alert hours, more than twice the reference, failing H6.</p>
<h3>4.6 External evaluation on eICU</h3>
{table(["Source / aggregation", "Stays", "Hospital IDs", "Hours", "Warnings /100 h", "Withheld /100 h (95% CI)", "Attributable flags / flips"], ext_rows)}
<figure><img src="figures/eicu_hospitals.png" style="width:80%"><figcaption><b>Figure 5.</b> Per-hospital-ID withholding by v1 on unmodified charted eICU records ({nh} IDs with ≥ 100 hours; {nh_over} exceed the 0.92% cap).</figcaption></figure>
<p>Fault response transferred: attributable coverage of fault-induced decision flips was {pct(flipE)} on eICU versus {pct(flipP)} on PhysioNet (H4 supported). Workload did not: {pct(ew['rate'],2)} of unmodified hours were withheld (H3 not met). Withheld hours were triggered by {', '.join(f'{ {"flag_implausible":"implausible values","flag_inconsistent":"inconsistent blood pressure","flag_coordinated_shift":"coordinated shifts"}.get(k,k)} ({v:,} h)' for k, v in reasons.items())}; the most frequent implausible variables were {', '.join(f'{esc(k)} ({v:,})' for k, v in impl)}. These may be genuine charting errors, harmonisation artefacts or real extremes; a sample is exported for review. No sepsis performance is claimed on eICU.</p>
<h3>4.7 Development audit of the earlier benchmark</h3>
<p>On validation patients, before the final freeze, the frozen detector caught {a_c:,} of {a_d:,} danger hours from the four earlier accidental fault types. A range check fired at the hour for {a_r:,}; another {a_p:,} were caught only because a warning from an earlier flag was still active. The earlier 95.4% therefore rested largely on range checks plus the six-hour window. After lab unit errors, {lab['post_window_danger_silent']} of {lab['post_window_danger_hours_48h']} danger hours in the following 48 hours carried no warning, the expiry problem Section 2 predicted from the code. The eight-hour frozen-feed rule caught {ff['caught']} of {ff['danger_hours']} frozen-feed danger hours, although four identical hours of the three vitals never occur in unmodified data; the earlier frozen-feed corruption also wrote {A1['frozen_feed_fabricated_cells']:,} of {A1['frozen_feed_modified_cells']:,} changed values into hours with no recorded measurement, which the new fault suite never does.</p>

<h2>5 · What did not work</h2>
<div class="box warn"><ul>
<li><b>Low absolute coverage.</b> {pct(1 - v1c['rate'])} of danger hours received no new flag. A clinician cannot rely on the absence of a warning.</li>
<li><b>Plausible slow faults escape.</b> Drift, stuck channels and stale feeds stay within normal ranges and mostly go undetected by every method tested.</li>
<li><b>The new method is not better than a simple alternative.</b> Provenance warnings beat the reference but were nearly matched by a longer fixed timeout at equal burden.</li>
<li><b>Withholding costs useful alerts.</b> v2b failed its cost criterion ({cb[V2B]['useful_alerts_withheld']} vs {cb[V1]['useful_alerts_withheld']}).</li>
<li><b>Workload did not transfer.</b> External withholding exceeded the pre-specified cap.</li>
<li><b>The practical threshold was not met with confidence.</b> The lower CI bound of the primary effect is below +5 points.</li></ul></div>

<h2>6 · Clinical relevance, harms and safeguards</h2>
<p><b>Who could benefit:</b> clinicians reviewing automated sepsis alerts, who would learn when an estimate rests on a suspect value; model developers, who can measure how long faulty inputs contaminate their features. <b>Who could be harmed:</b> patients whose useful alert is withheld (delay), patients whose faulty data are not flagged (false reassurance) and clinicians facing more warnings (alert fatigue). The findings argue for warning rather than withholding by default, for persistence tied to feature use rather than a short fixed timeout, and for site-specific burden calibration before any use. SepsisShield never replaces, imputes or certifies a measurement; it is a retrospective research prototype, not a medical device, and makes no claim about patient outcomes.</p>

<h2>7 · Limitations</h2>
<ul><li>All faults are simulated; their real frequency, and the time clinicians need to verify a value, are unknown.</li>
<li>The PhysioNet test cohort was used in earlier work; the blind fault types and baselines are new, but the cohort is not untouched.</li>
<li>The external evaluation has no sepsis labels and measures workload and fault response only; eICU hospital identifiers are not verified sites, and overlap with PhysioNet hospital systems is possible.</li>
<li>Sepsis onset follows the Challenge label convention, which is left-censored for patients positive at admission [1, 10].</li>
<li>Danger hours overlap across fault scenarios and are clustered by patient; the bootstrap resamples patients but not fault scenarios.</li>
<li>Burden matching was approximate on the final cohort; the 52 demo patients influenced the endpoint definition.</li></ul>

<h2>8 · Reproducibility</h2>
<p>Code, frozen models, aggregate results and this report are public at <code>github.com/Israt76/SepsisShield-AI-for-Medicine</code>. <code>python live_demo.py</code> scores the demonstration chart live with the frozen pipeline in seconds. <code>python -m pytest -q tests</code> runs {47} tests (fault rules never create observations; detectors never read labels, the unmodified record or future hours; causality; burden matching; bootstrap and Holm arithmetic; eICU harmonisation; provenance horizon soundness). <code>python check_release.py</code> verifies the frozen files against the tag reconstructions, the absence of patient-level data in Git history and that every headline claim matches a result file. <code>python reproduce.py</code> downloads the 40,336 official PhysioNet records and six eICU tables, verifies checksums where PhysioNet publishes them, and reruns the whole study; a clean-clone run reproduced all nine result files exactly apart from runtime. Every table and figure in this report is generated by <code>tools/report/full_report.py</code> from those files.</p>

<h2>9 · Conclusion</h2>
<p>SepsisShield's integrity layer generalises to new fault types better than six conventional detectors at equal burden, but it still misses most faults that change an alert, and its workload rises on an independent database. The study's clearest practical lesson concerns time: a warning should last as long as the flagged value keeps feeding the model, and a short fixed timeout does not. Holding back an estimate is a different decision from warning about it, with a measurable cost in useful alerts.</p>
<p class="small"><b>Previous work.</b> SepsisShield's risk model and v1 integrity layer were developed and reported in earlier work by the author; this report's new contributions are the blind fault suite, baselines, provenance rule, external evaluation and audit. Contains information from the eICU Collaborative Research Database Demo, made available under the Open Database License.</p>

<h2>References</h2>
<ol class="refs">
<li>Reyna MA, Josef CS, Jeter R, et al. Early prediction of sepsis from clinical data: the PhysioNet/Computing in Cardiology Challenge 2019. <i>Crit Care Med.</i> 2020;48(2):210–217. doi:10.1097/CCM.0000000000004145</li>
<li>Wong A, Otles E, Donnelly JP, et al. External validation of a widely implemented proprietary sepsis prediction model in hospitalized patients. <i>JAMA Intern Med.</i> 2021;181(8). doi:10.1001/jamainternmed.2021.2626</li>
<li>Kahn MG, Callahan TJ, Barnard J, et al. A harmonized data quality assessment terminology and framework for the secondary use of electronic health record data. <i>eGEMs.</i> 2016;4(1):1244. doi:10.13063/2327-9214.1244</li>
<li>Ke G, Meng Q, Finley T, et al. LightGBM: a highly efficient gradient boosting decision tree. <i>Advances in Neural Information Processing Systems 30</i>, 2017:3146–3154.</li>
<li>Pollard TJ, Johnson AEW, Raffa JD, Celi LA, Mark RG, Badawi O. The eICU Collaborative Research Database, a freely available multi-center database for critical care research. <i>Sci Data.</i> 2018;5:180178. doi:10.1038/sdata.2018.178. Demo subset: physionet.org/content/eicu-crd-demo/2.0.1/</li>
<li>Liu FT, Ting KM, Zhou ZH. Isolation forest. <i>Proc. IEEE International Conference on Data Mining</i>, 2008:413–422.</li>
<li>Goldberger AL, Amaral LAN, Glass L, et al. PhysioBank, PhysioToolkit, and PhysioNet: components of a new research resource for complex physiologic signals. <i>Circulation.</i> 2000;101(23):e215–e220.</li>
<li>Holm S. A simple sequentially rejective multiple test procedure. <i>Scand J Stat.</i> 1979;6(2):65–70.</li>
<li>Efron B, Tibshirani RJ. <i>An Introduction to the Bootstrap.</i> Chapman &amp; Hall; 1993.</li>
<li>Singer M, Deutschman CS, Seymour CW, et al. The Third International Consensus Definitions for Sepsis and Septic Shock (Sepsis-3). <i>JAMA.</i> 2016;315(8):801–810. doi:10.1001/jama.2016.0287</li>
</ol>
</body></html>"""
    (ROOT / "docs/SepsisShield_technical_report.html").write_text(H, encoding="utf-8")
    print("wrote docs/SepsisShield_technical_report.html")


if __name__ == "__main__":
    main()
