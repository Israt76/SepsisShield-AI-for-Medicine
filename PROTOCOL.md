# SepsisShield validation study — pre-registered protocol (v1)

**Status:** written and committed **before** any PhysioNet or eICU data was processed by the new study
code (`study/`). Frozen by git tag `protocol-v1`. The final runners refuse to run unless the files that
define the benchmark (`study/faults.py`, `study/endpoints.py`, `study/protocol_config.json`, this file)
are byte-identical to that tag. A second tag, `freeze-final`, freezes all code and models after
development work and before the final cohort and eICU are evaluated.
Machine-readable version: `study/protocol_config.json`.

Author: Israt Jahan Aunika (sole author).

## 1. Research question

Does SepsisShield's input-integrity safety layer generalise beyond the benchmark it was developed on,
and does it give a measurable benefit over strong conventional alternatives at the same false-warning
and withholding burden?

## 2. Disclosure of prior exposure (read this first)

* **PhysioNet 2019 test cohort (8,068 patients)** has been evaluated many times in earlier SepsisShield
  submissions (GIBC V2, ML Empowerment 3.0, AI4S) and the JCSTS paper. The integrity detector design
  was revised after looking at test-cohort benchmark results (AUDIT.md §2). It is **not** an untouched
  cohort. What is new here is the fault mechanisms (§5), which were never used to design or tune any
  detector, and the baselines (§6).
* **PhysioNet validation cohort (4,034 patients)** was used for model tuning, calibration, the alert
  threshold, the ensemble-disagreement threshold and the AI4S validation replication. In this study it
  is the **development** cohort.
* **eICU-CRD Demo** has never been loaded, inspected or used by any SepsisShield code before this
  protocol. Before tag `freeze-final` only its schema documentation is used; the files are opened only
  to run the frozen harmonisation, and its integrity results only after `freeze-final`.
* The previously reported 95.4% (6,481 / 6,790) remains in the repository unchanged.

## 3. Methods under test

* **Reference (`sepsisshield_v1`)**: the shipped SepsisShield (models/, src/integrity.py) unchanged.
  withhold = trust LOW; flag = trust ≠ HIGH.
* **Baselines** (`study/detectors.py`), all given the same raw hourly inputs and nothing else:
  1. `range_only`: physiological range checks (the same table SepsisShield uses).
  2. `range_consistency`: range checks + blood-pressure consistency rules (+ soft device-discordance warning).
  3. `robust_z`: max robust z-score over all variables and hour-to-hour vital changes (training medians/MADs).
  4. `isolation_forest`: Isolation Forest (200 trees) on last-observed vitals, 1-h changes and key labs, fitted on 200,000 training hours.
  5. `personal_temporal`: deviation from the patient's own previous-12-observed-hour median/MAD (max over vitals).
  6. `ensemble_disagreement`: the 5-model log-odds spread already computed by SepsisShield.
* **Matched burden.** Baselines 3–6 have two thresholds (withhold; flag, kept 6 h like the reference's
  persistence). Both are fitted on **development clean hours** so that their withhold and flag rates equal
  the reference's rates on the same hours. Rule baselines 1–2 have no free threshold; they are reported
  at their natural burden with that burden shown beside every result, plus operating curves.
* **Improved variant (`sepsisshield_v2`)** — optional. May be developed on the development cohort using
  **only** clean data and the four AI4S accidental fault types. The blind faults of §5 must not be used to
  design it. It is evaluated only if frozen under `freeze-final`; otherwise it is reported as not run.

## 4. Data

* PhysioNet/CinC 2019 training sets A and B (40,336 patients), patient split `split_patients(seed=0)`
  (train 70% / validation 10% / test 20%, stratified by hospital × outcome); the runner asserts that the
  split reproduces `results/test_patients.parquet`. Files verified against PhysioNet's SHA256SUMS.
* eICU-CRD Demo v2.0.1 (open access, ODbL), files verified against PhysioNet's SHA256SUMS.
  Harmonisation rules are fixed in `study/eicu.py` (time axis, hourly median, charted vitals as primary
  source with monitor stream as sensitivity analysis, BP device rule, unit-checked lab mapping,
  inclusion age ≥ 18, stay ≥ 8 h, ≥ 1 HR). **No forward filling, no imputation, no sepsis labels.**
* eICU hospital identities are de-identified; overlap with PhysioNet hospital systems cannot be excluded,
  so eICU is described as "an external multi-hospital database", not as "20 previously unseen hospitals".

## 5. Blind stress-test faults (`study/faults.py`)

Eight mechanisms, none used before in SepsisShield, each only altering values that were actually recorded
(never creating an observation): `vital_decimal` (one vital ×10 or ÷10 for one hour), `lab_decimal`
(first observed key lab in a 12-h window ×10 or ÷10), `wrong_patient` (6 h of vitals replaced by another
patient's), `gradual_drift` (one vital drifts linearly to ±35 bpm / ±35 mmHg SBP / ±25 MAP / ±1.8 °C /
±8% SpO₂ / ±12 breaths over 12 h), `async_bp` (SBP replaced by the patient's SBP 3 h earlier while
DBP/MAP stay current, 6 h), `stuck_channel` (one of HR, SpO₂, Resp, SBP stuck at its window-start value
for 10 h), `stale_feed` (all vitals replaced by the patient's values 6 h earlier, 6 h),
`simultaneous` (drift + stuck channel + lab decimal in one 10-h window). Negative control `none`:
windows chosen, nothing changed. Window placement: septic patients start in [onset−12, onset+3−W+1],
others uniformly. Seeds: fault 20261201 (eICU: 20261202), cohort sample 7, bootstrap 20261204.
Cohorts: development = all septic + 1,250 non-septic validation patients; final = all 586 septic +
2,500 non-septic test patients (same sampling rule and seed as AI4S).

## 6. Endpoints

Exposure period of a patient = first modified hour through last modified hour + 24 h. Because records
are identical before the first modification and the pipeline is causal, every decision change in the
exposure period is caused by the fault (checked by a test).

* **Primary:** among *danger hours* in the exposure period (alert flipped by the fault **and** wrong:
  timely alert suppressed inside onset−12…onset+3, or alert created outside it), the share flagged
  (warn or withhold) **attributably** (not flagged at the same hour on the unmodified record), pooled
  over the 8 blind faults, final cohort.
* **Secondary:** same restricted to modified hours (AI4S definition); flag and withhold separately;
  attributable withholds; label-free flip-hour coverage; coverage of all exposure hours; per-fault
  results; detection latency (first modified hour → first flag, within 24 h); post-window silent danger
  hours (danger hours after the window while the method shows no flag); suppressed-alert coverage;
  negative-control flag rate; on the unmodified cohort: flags and withholds per 100 patient-hours and
  useful alerts (alert hours inside onset−12…onset+3) unnecessarily withheld.
* Unmodified records are **not** assumed error-free; flags on them are reported as "flags on unmodified
  records", not as false positives, with the triggering check.

## 7. Statistical analysis plan

* 95% CIs: patient-level bootstrap, B = 1,000, paired across methods (identical resamples).
* Primary comparison: `sepsisshield_v1` vs each of the 6 baselines on the primary endpoint; two-sided
  bootstrap p-values; Holm correction over the 6 comparisons; α = 0.05. The **primary comparator** is
  the matched-burden score baseline with the highest development-cohort primary endpoint (chosen from
  development results only, recorded before `freeze-final`).
* Effect size: absolute difference in proportions (percentage points) with paired CI; counts and
  denominators always shown.
* No interim looks at final-cohort or eICU results; each final runner is executed once. Any re-run (e.g.
  after a crash) is logged with its reason in `results/study/RUNLOG.md`.

## 8. External evaluation on eICU (label-free)

E1: share of unmodified eICU patient-hours withheld / flagged, overall and per hospital, with the checks
that fired, for every method at its PhysioNet-fitted thresholds; 200 withheld hours exported for manual
review. E2: the 8 blind faults injected into eICU records; label-free endpoints (flip-hour coverage,
attributable flags). E3: descriptive zero-shot alert hours per 100 patient-hours. Run for the primary
(charted) source and the monitor-stream sensitivity source.

## 9. Hypotheses and pre-specified success / failure criteria

* **H1 (primary):** `sepsisshield_v1` attributably flags a larger share of danger hours than the primary
  comparator. *Supported* if the paired difference is > 0 with Holm-adjusted p < 0.05. *Practically
  meaningful* if the difference is ≥ 5 percentage points.
* **H2:** SepsisShield's advantage is not explained by range checks alone: v1 − `range_only` > 0 on the
  primary endpoint (reported with both methods' burdens).
* **H3 (transfer of burden):** on unmodified eICU charted records the v1 withhold rate is ≤ 2 × its
  PhysioNet test-cohort rate (i.e. ≤ 0.92% of patient-hours).
* **H4 (transfer of detection):** on eICU, v1's attributable flip-hour coverage of blind faults is within
  10 percentage points of its PhysioNet final-cohort value.
* **Failure criteria (reported as such, not re-analysed):** H1 not supported; v1 below any baseline with
  a CI excluding 0; H3 violated; negative-control flag rate > 2 × the unmodified-cohort flag rate.

## 10. Safety constraints

The system never replaces, imputes or certifies a measurement; it only warns or withholds. Simulated
faults are labelled as simulated. No claim of clinical benefit, patient outcome improvement or
deployment readiness is made. eICU results are not sepsis-prediction validation.

## 11. Deviations

Any deviation from this protocol after tag `protocol-v1` is recorded below with date and reason.

* (none yet)
