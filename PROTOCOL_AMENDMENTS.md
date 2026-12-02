# Protocol amendments and disclosures

`PROTOCOL.md` is byte-frozen by tag `protocol-v1` (the final runners verify this), so deviations and
amendments are recorded here instead of in its §11. This file and `study/provenance.py` are frozen by
tag `amendment-1`, which was created **before any PhysioNet or eICU study data was processed** (the
datasets had not yet been provided to the analysis environment). The final runners refuse to run if
either file changed after that tag.

## D1. Smoke testing on 52 real test-cohort patients (disclosure)

The repository ships 52 held-out **test-cohort** patients (`app/demo_patients.parquet`, used by the
dashboard). They were used to smoke-test the study code:

1. **Before `protocol-v1`**: running every fault type, the six baselines and the endpoints on these 52
   patients. Numbers seen: per-fault modified / danger hour counts (e.g. lab_decimal: 40 modified hours,
   0 danger hours among modified hours), development-style matched-burden rates on these 52 patients
   (v1 withhold 1.01%, flag 8.94%), and a toy pooled bootstrap of the primary endpoint over 78 danger
   hours: v1 6.4%, range_only 5.1%, range_consistency 5.1%, robust_z 1.3%, isolation_forest 3.8%,
   personal_temporal 2.6%, ensemble_disagreement 14.1% (thresholds fitted on the same 52 patients, so
   not comparable to the study). **One design decision was influenced by this smoke test**: seeing that
   single-hour lab faults produce almost no danger hours *inside* the modified hours led to defining the
   primary endpoint over the exposure period (first modified hour to last + 24 h) rather than over modified
   hours only. The modified-hours version is retained as a secondary endpoint.
2. **Before `amendment-1`**: running the v2 candidates on the same 52 patients. Numbers seen: clean flag
   rate v1 8.94% → v2a 12.2%; withhold v1 1.01% → v2b 1.83%; and, after injecting vital_decimal /
   lab_decimal / simultaneous faults, the count of feature-contaminated hours after a flagged modification
   covered by the v2 horizon (459/459, 284/284, 308/347) versus v1's 6-h warning (332, 141, 168). No v2
   rule or parameter was changed after seeing these numbers (v2 has no tunable parameter).

These 52 patients are part of the final cohort's clean-burden denominator (8,068 patients) and may be in
the final benchmark sample; this is a minor additional exposure on top of the prior exposure disclosed in
PROTOCOL.md §2.

## D2. Dataset checksum limitations (disclosure)

PhysioNet's root `SHA256SUMS.txt` for the 2019 Challenge does not list the individual patient `.psv`
records, so per-record official verification is not possible. `tools/fetch_data.py` verifies every file
that *is* listed and present (e.g. archives), reports which listed entries were verified and which were
not available, and writes `data/MANIFEST_physionet.json` with our own SHA-256 of every PSV record and an
aggregate hash, so that others can confirm they hold byte-identical inputs. Counts (40,336 records;
20,336 set A, 20,000 set B) are checked against the published dataset description. eICU demo files are
verified against PhysioNet's `SHA256SUMS.txt` where listed. Raw data are never committed (`.gitignore`).

## A1. Feature-provenance-aware integrity warnings (amendment 1)

**Motivation (found by code reading before any study data was processed).** The shipped warning
persists for a fixed 6 h after an input flag, but the shipped model keeps using a flagged value longer:
last-observed values persist until re-measurement; 6/12-h rolling statistics of 7 vitals persist 11 h
beyond that; `_delta` features of 6 key labs use it as the previous value until two further draws; and
the `_cummax` features of the same labs carry it at every later draw for as long as it is the running
maximum. Trust can therefore return to HIGH while the displayed risk still depends on a value the
system itself flagged.

**Methods (fully specified in `study/provenance.py`; no tunable parameters).**
* `sepsisshield_v2a`: v1 plus *warn* at every hour inside the influence horizon of a hard-flagged value
  (implausible, jump, inconsistent BP, coordinated shift, flatline), where the horizon is derived from the
  feature definitions in `src/features.py`. Causal: membership of hour s uses only hours ≤ s.
* `sepsisshield_v2b`: v2a plus *withhold* while a value flagged as impossible / impossible BP combination /
  coordinated normalising shift is still that variable's last-observed value (the model's current input).
* **Equal-burden control `v1_timeout_matched`**: v1 with the 6-h persistence replaced by a fixed K hours,
  K ∈ {6,…,96} chosen on **development clean data** so its flag rate is closest to v2a's development clean
  flag rate. This separates "smarter persistence" from "more warnings".
* v1 (`models/`, `src/`) is not modified. v2 never alters a value, prediction or threshold.

**Endpoints (final cohort, blind faults of PROTOCOL.md §5; same bootstrap and seeds).**
* A1-primary: among *feature-contaminated exposure hours* (any model feature differs from the unmodified
  record), the share flagged — v2a vs `v1_timeout_matched` (paired difference, 95% CI).
* A1-secondary: same vs v1; `flag|danger` and `attr_flag|danger` for v2a, v2b, timeout control, v1;
  `withhold|danger` for v2b vs v1; clean-cohort flag / withhold per 100 patient-hours; useful alerts
  unnecessarily withheld (v2b vs v1); silent contaminated hours per fault type; the same label-free
  quantities on eICU.
* Feature contamination is computed by comparing the clean and faulted feature matrices; it is an
  evaluation-side quantity and is never available to any detector.

**Hypotheses and criteria.**
* **H5:** v2a flags a larger share of contaminated exposure hours than `v1_timeout_matched` (paired
  difference > 0, 95% CI excluding 0). If not supported, the conclusion is that a longer fixed timeout is
  as good as provenance at equal burden, and that is reported.
* **H6 (cost):** on the unmodified final cohort, v2a's flag rate exceeds v1's by ≤ 5 percentage points;
  v2b's useful-alert withhold rate is ≤ 2 × v1's. Violations are reported as failures.
* **H7:** v2b withholds a larger share of danger hours than v1 (paired difference > 0, CI excluding 0).
* H5–H7 are tested without multiplicity adjustment and are labelled exploratory-confirmatory
  (pre-specified, single amendment, not part of the H1 Holm family).

## A2. Changes to code that are not part of the frozen benchmark definition

`study/run_benchmark.py`, `study/run_eicu.py`, `study/detectors.py`, `study/eicu.py` may change until
`freeze-final` (bug fixes, the amendment-1 methods). Every such change is in the git history.
