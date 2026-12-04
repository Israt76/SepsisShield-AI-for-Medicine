# SepsisShield · How long should an ICU data warning last?

[Interactive synthetic replay](https://israt76.github.io/SepsisShield-AI-for-Medicine/) · [Demo video](https://youtu.be/iJJhN7SZPEk) · [Full technical report](docs/SepsisShield_technical_report.pdf) · [Study summary](docs/validation_study.pdf) · [Full results](results/study/final/REPORT.md)

One erroneous temperature can disappear from the chart while still affecting a risk estimate through last-observed values and rolling features. The replay compares a six-hour warning, a warning tied to feature history, and stricter withholding. Both sequences are invented and precomputed by the frozen five-model LightGBM pipeline. This is a retrospective research prototype.

## Evaluation

[Interpretation, suppressed alerts and external error review](docs/analysis_notes.md)

On eight simulated faults, the reference newly flagged **816/4,435 danger hours** versus **546/4,435** for the development-selected temporal baseline. The paired difference was **+6.09 percentage points** (95% CI +3.82 to +8.27). Most danger hours received no new flag.

Provenance added **0.89 points** of coverage of contaminated feature hours over a development-matched 13-hour timeout. The stricter policy withheld **88 vs 38** useful alert hours. On external charted eICU data the reference withheld **1.28%** of hours, exceeding the **0.92%** limit. The external study measured workload and simulated-fault response without sepsis labels. The 2,010 eligible charted stays have 177 distinct recorded hospital IDs; the official demo description specifies 20 source hospitals. The discrepancy is unresolved, so the ID count is not a verified count of physical hospitals.

The PhysioNet test cohort informed earlier detector research. The prior 95.4% coverage result used a different fault suite, denominator and attribution rule. The [report](docs/validation_study.md) records all seven decisions. The [run log](results/study/RUNLOG.md) includes the timing correction and repeats.

## Run without patient data

Use Python 3.11 and Git. Clone the full history including tags.

```sh
git clone https://github.com/Israt76/SepsisShield-AI-for-Medicine.git
cd SepsisShield-AI-for-Medicine
python -m venv .venv
# Activate .venv with your platform's normal command.
python -m pip install -r requirements.txt
python -m pytest -q tests
python check_release.py
python build_demo.py
python -m http.server 8000 --directory docs
```

Open http://localhost:8000. Select **Inject unit error**, then **20 · No new reading**. The three decisions diverge. Switch back to **Original input** to compare the estimate at the same hour. The public tests use synthetic sequences. The private legacy dashboard suite relies on real examples and is preserved separately.

## Run it live (seconds, no data download)

`python live_demo.py` builds the invented ICU chart in memory, scores it with the five frozen models and the frozen integrity layer, applies the provenance variants, and prints the decisions shown in the web replay (hour 20: 1.27% with the unit error, 0.17% without). `python -m pytest -q tests` and `python check_release.py` run the test suite and the release checks.

## Reproduce from official inputs

Run `python reproduce.py` in a disposable, full clone. It downloads 40,336 individual PhysioNet records and six eICU tables, compares input digests, rebuilds the test split locally, runs the audit and both benchmarks plus three eICU variants, and compares the nine scientific JSON outputs against Git. Allow time for many HTTPS requests and several CPU-only runs. The reference environment used Windows, Python 3.11 and 32 GB of RAM. Raw data and per-hour outputs stay local. Do not commit or upload them.

The comparison ignores runtime and the reconstructed freeze commit ID. Platform-dependent numerical differences cause a visible failure for inspection. Undefined rates in the frozen Python JSON outputs are NaN. Score thresholds and the timeout are selected on the validation split. The split seed is 0, sample seed 7, injection seeds 20261201 and 20261202, and patient-bootstrap seed 20261204. See [configuration](study/protocol_config.json).

After a full run, `python audit_primary.py` independently groups the locally generated hourly decisions by patient and method, regenerates the bootstrap draws, and checks all six paired primary intervals. The [source map](source_map.json) lists the private and public commit IDs and protected Git blob IDs cross-checked during export.

Run `python study/make_report.py final` and `python tools/report/study_summary.py` to regenerate the tables. The PDF additionally requires `reportlab==4.4.6` and `python tools/report/study_pdf.py`.

## Provenance and attribution

This is a sanitized export after evaluation. Public tags reconstruct the protected source snapshots for the freeze checks. Their timestamps cannot establish pre-registration. The original private tagged commits were `f641157` (protocol), `e8dfd6e` (provenance), `55ecebe` (timing correction), and `c9f80b9` (final freeze). The original annotated tag objects for the protocol (`8577123`, tagger time 2026-12-01 22:27 ET) and the provenance amendment (`32ba441`, 2026-12-02 09:17 ET) predate the first full-cohort run (11:08 ET, run log). Tagger times are self-reported, so they support but do not prove this ordering. The private repository can be shown on request. Frozen documents describe the private source repository, including its 52 real demo patients. The public release contains aggregate results, fitted models and synthetic demo inputs only.

Research by Israt Jahan Aunika. The model uses LightGBM and scikit-learn isotonic calibration. The utility implementation follows the Challenge scoring convention. Dependency versions are in requirements.txt. Code is MIT licensed. Data licenses apply separately.

- [Reyna et al., PhysioNet/CinC Challenge 2019 v1.0.0](https://physionet.org/content/challenge-2019/1.0.0/) under CC BY 4.0. Official checksums cover three ancillary files. The record digest is generated locally.
- Contains information from the [eICU Collaborative Research Database Demo v2.0.1](https://physionet.org/content/eicu-crd-demo/2.0.1/) under the [Open Database License](https://physionet.org/files/eicu-crd-demo/2.0.1/LICENSE.txt). All six input checksums were verified.
- [LightGBM](https://github.com/microsoft/LightGBM), [scikit-learn](https://github.com/scikit-learn/scikit-learn), [official scoring code](https://github.com/physionetchallenges/evaluation-2019).
