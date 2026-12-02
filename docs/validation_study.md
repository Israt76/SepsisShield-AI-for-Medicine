# When does an ICU data warning earn its burden?

## SepsisShield validation study · AI for Medicine 2026

The reference detector newly flagged 816/4,435 simulated-fault danger hours (18.4%). The strongest validation-selected score baseline, personal_temporal, newly flagged 546/4,435 (12.3%). The paired difference was +6.09 percentage points (95% CI +3.82 to +8.27).

## What was measured

The final stress sample contained 3,086 stays, including 586 labeled septic. Eight simulated mechanisms modified recorded measurements. Exposure extended 24 hours beyond the last change. A danger hour required an alert suppressed inside the useful window or created outside it. Attributable flags had to be absent at the same hour on the original record. Overlapping hours across fault scenarios are repeated observations clustered by patient.

Four score baselines matched the reference warning and withholding burdens on development data. Two rule baselines retained their natural burden. The fixed timeout matched the provenance variant's development warning burden. Paired intervals use 1,000 patient resamples. H1 uses Holm adjustment across six comparisons. H5–H7 are pre-specified amendment analyses without multiplicity adjustment. A bootstrap p printed as zero means no resample in the opposite tail.

## Pre-specified decisions

| Hypothesis | Decision | Measurement |
|---|---|---|
| H1 | Supported | v1 minus personal temporal gave +6.09 percentage points (95% CI +3.82 to +8.27). No opposite-tail resample in 1,000 draws. The Holm criterion passed. The practical threshold was +5 points. |
| H2 | Supported | v1 minus range checks: +7.03 percentage points (95% CI +5.72 to +8.39). Their natural flag burdens were 5.14 and 0.80 per 100 h. |
| H3 | Criterion missed | 1,579/123,101 unmodified eICU hours withheld (1.28%). Pre-specified cap 0.92%. |
| H4 | Supported | Attributable flip coverage was 18.3% on eICU and 17.6% on PhysioNet. Tolerance ±10 points. |
| H5 | Supported | v2a minus the 13-hour fixed timeout on feature-contaminated hours: +0.89 percentage points (95% CI +0.64 to +1.16). |
| H6 | Criterion missed | Additional v2a flags per 100 h: 2.02 (cap 5). Useful alert hours withheld: v2b 88/4846, v1 38/4846 (cap twice v1). |
| H7 | Supported | v2b minus v1 on danger hours withheld: +9.38 percentage points (95% CI +7.73 to +11.21). |

## Where the advantage ends

V1 left 3,619 danger hours without a new flag. Coverage depended on the fault. On wrong-patient errors, the personal temporal detector flagged more danger hours than v1. Stale feeds, gradual drift and stuck channels often passed silently. Unmodified records can already contain errors.

V1 flagged 5.91% of unchanged control windows versus 5.14% of all unmodified hours. Neither the twofold control limit nor the rule against an inferior pooled comparison was triggered. Burden matching was approximate. The final provenance and timeout policies flagged 7.16 and 7.23 hours per 100.

## External transfer

The eICU demo has no sepsis endpoint in this study. The table measures warning workload and responses to injected errors. Alert frequency is descriptive. Repeated ICU stays are clustered by patient for intervals.

| Source and aggregation | Stays | Hospitals | Hours | v1 flags /100 h | v1 withheld /100 h (95% CI) | Attributable flags / flips | Alert hours /100 h |
|---|---:|---:|---:|---:|---:|---:|---:|
| charted median | 2010 | 177 | 123,101 | 12.24 | 1.28 (0.90–1.75) | 959/5,251 | 38.71 |
| monitor median | 2176 | 185 | 134,301 | 11.67 | 1.64 (1.26–2.09) | 920/4,611 | 40.65 |
| charted last | 2010 | 177 | 123,101 | 13.20 | 1.41 (1.02–1.87) | 961/5,288 | 38.88 |

On charted medians the provenance contrast was +3.47 percentage points (95% CI +2.85 to +4.03). Flag burdens diverged to 16.18 versus 15.31 per 100 h, which limits interpretation as a comparison at equal workload.

## Interpretation and limits

The PhysioNet test cohort informed earlier detector design. Fifty-two demo patients also informed the exposure definition. The independent database tests transfer of workload and synthetic-fault response. The natural frequency of these faults, review time, adverse events, and effects on clinicians or patients remain unknown. Withholding a useful warning can delay review. A normal-looking chart can still contain a plausible wrong value.

The endpoint uses the Challenge label convention. For patients already positive at the first observation, actual clinical onset is left-censored. The original timing error and its correction were documented before the full development and final evaluations.

[Complete internal counts, burdens, contrasts and fault breakdown](../results/study/final/REPORT.md) · [External aggregate outputs](../results/study/eicu) · [Protocol](../PROTOCOL.md) · [Timing amendment](../TIMING_AMENDMENT.md) · [Run log](../results/study/RUNLOG.md)

Contains information from the [eICU Collaborative Research Database Demo 2.0.1](https://physionet.org/content/eicu-crd-demo/2.0.1/) under the [Open Database License](https://physionet.org/files/eicu-crd-demo/2.0.1/LICENSE.txt). PhysioNet/CinC Challenge 2019 data are available under CC BY 4.0.

Frozen evaluation commit: `c9f80b9a4cbdeb737e7f81cf8ec850abfb70a3d0`. Regenerate with `python tools/report/study_summary.py`.
