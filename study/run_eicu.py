"""External, label-free evaluation of the frozen input-integrity layer on eICU-CRD Demo (protocol §8).

No eICU data is used to fit or tune anything. Every threshold comes from PhysioNet training /
validation patients. Sepsis labels are not derived; no sepsis-prediction performance is claimed.

E1  burden on unmodified eICU records: share of patient-hours flagged / withheld, per hospital,
    with reasons (which check fired), patient-level bootstrap CIs. Unmodified records are not assumed
    to be error-free: a flag can be a true data problem; examples are exported for manual review.
E2  blind faults injected into eICU records: label-free endpoints (decision flips caused by the fault,
    attributable flags) for every method at its PhysioNet-matched thresholds (no refitting).
E3  descriptive: zero-shot risk distribution and alert hours per 100 patient-hours.
"""
from __future__ import annotations
import json, sys, time
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT / "study"))
import pipeline, integrity  # noqa: E402
import faults, endpoints as E  # noqa: E402
import run_benchmark as RB  # noqa: E402

OUT = ROOT / "results" / "study" / "eicu"
CHECKS = ["flag_implausible", "flag_inconsistent", "flag_coordinated_shift", "flag_jump", "flag_flatline",
          "flag_discordant", "flag_unit_note"]


def boot_rate(x, pid, B=1000, seed=20261204):
    pid = np.asarray(pid); x = np.asarray(x, float)
    up, inv = np.unique(pid, return_inverse=True)
    num = np.bincount(inv, x, len(up)); den = np.bincount(inv, minlength=len(up)).astype(float)
    rng = np.random.default_rng(seed)
    bs = [num[i].sum() / den[i].sum() for i in (rng.integers(0, len(up), len(up)) for _ in range(B))]
    return {"rate": float(num.sum() / den.sum()), "count": int(num.sum()), "hours": int(den.sum()),
            "patients": int(len(up)), "ci": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]}


def main(source="charted", agg="median"):
    t0 = time.time()
    meta = {"frozen_commit": RB.assert_frozen(), "source": source, "aggregation": agg}
    OUT.mkdir(parents=True, exist_ok=True)
    f = ROOT / "data" / "processed" / ("eicu_hourly.parquet" if (source, agg) == ("charted", "median")
                                       else f"eicu_hourly_{source}_{agg}.parquet")
    ext = pd.read_parquet(f).sort_values(["patient_id", "hour"]).reset_index(drop=True)
    keep = ["patient_id", "hospital", "hour", *integrity.PLAUSIBLE, "Age", "Gender", "Unit1", "Unit2",
            "HospAdmTime", "ICULOS"]
    raw = ext[keep].copy()
    # thresholds and baselines exactly as in the PhysioNet study (fitted on PhysioNet only)
    ph = RB.load_raw()
    tr, va, _ = RB.cohorts(ph)
    learned = RB.fit_baselines(ph[ph["patient_id"].isin(tr)])
    dev = ph[ph["patient_id"].isin(va)].sort_values(["patient_id", "hour"]).reset_index(drop=True)
    match = RB.match_thresholds(dev, pipeline.score(dev)[0], learned)
    icfg = integrity.load_cfg()
    sc, clean_features = pipeline.score(raw)
    det, scores = RB.all_methods(raw, sc, icfg, learned, match["thresholds"])
    pid = raw["patient_id"]
    patient = ext["uniquepid"]
    if patient.isna().any():
        raise ValueError("Missing eICU patient identifier for clustered uncertainty")
    res = {"meta": meta, "cohort": {"stays": int(pid.nunique()), "hours": int(len(raw)),
                                    "hospitals": int(raw["hospital"].nunique())}}
    # E1
    e1 = {}
    for k, d in det.items():
        e1[k] = {"withhold": boot_rate(d["withhold"], patient), "flag": boot_rate(d["flag"], patient)}
    res["E1_clean_burden"] = e1
    res["E1_reasons_hours"] = {c: int(sc[c].sum()) for c in CHECKS}
    res["E1_reasons_low_hours"] = {c: int((sc[c] & (sc["trust"] == "LOW")).sum()) for c in CHECKS[:3]}
    iv = sc.loc[sc["flag_implausible"], "implausible_vars"].str.split().explode().value_counts()
    res["E1_implausible_vars"] = iv.to_dict()
    per_h = []
    for h, g in raw.groupby("hospital"):
        i = g.index.to_numpy()
        per_h.append({"hospital": h, "stays": int(g["patient_id"].nunique()), "hours": int(len(g)),
                      "withhold_rate": float(det["sepsisshield_v1"]["withhold"][i].mean()),
                      "flag_rate": float(det["sepsisshield_v1"]["flag"][i].mean()),
                      "methods": {name: {key: int(decisions[key][i].sum()) for key in ("flag", "withhold")}
                                  for name, decisions in det.items()}})
    res["E1_per_hospital"] = per_h
    ex = raw.join(sc[["trust", "implausible_vars", "jump_vars", "flag_inconsistent", "flag_coordinated_shift",
                      "flag_flatline"]])
    ex[ex["trust"] == "LOW"].head(200).to_csv(OUT / f"withheld_examples_{source}_{agg}.csv", index=False)
    # E3
    res["E3_descriptive"] = {"alert_hours_per_100": float(100 * sc["alert"].mean()),
                             "risk_quantiles": {q: float(sc["risk"].quantile(q)) for q in (0.5, 0.9, 0.99)},
                             "physionet_test_alert_hours_per_100": float(100 * (
                                 pd.read_parquet(ROOT / "results/test_predictions.parquet", columns=["prob"])["prob"]
                                 >= pipeline.load()[0]["threshold"]).mean())}
    # E2: blind faults, label-free
    rng = np.random.default_rng(json.load(open(ROOT / "study" / "protocol_config.json"))["fault_seed"] + 1)
    e2, tabs = {}, {}
    for kind in ["none"] + faults.KINDS:
        fr, mask, _, win = faults.inject(raw, kind, rng)
        fs, features = pipeline.score(fr)
        contaminated = RB.P.feature_contamination(clean_features, features, RB.FEATS)
        d2, _ = RB.all_methods(fr, fs, icfg, learned, match["thresholds"])
        flip = sc["alert"].to_numpy() != fs["alert"].to_numpy()
        expo = E.exposure_mask(pid, mask) if kind != "none" else mask
        e2[kind] = {"windows_injected": int((win["injected"] > 0).sum()), "exposure_hours": int(expo.sum()),
                    "flip_hours": int((expo & flip).sum()), "methods": {}}
        for n in d2:
            t = E.hour_table(patient, expo, np.zeros(len(raw), bool), flip, d2[n], det[n])
            t["contaminated"] = contaminated[expo]
            tabs.setdefault(n, []).append(t if kind != "none" else t.iloc[:0])
            e2[kind]["methods"][n] = E.summarize_hours(t)
            e2[kind]["methods"][n]["contaminated_hours"] = int(t["contaminated"].sum())
            e2[kind]["methods"][n]["silent_contaminated_hours"] = int((t["contaminated"] & ~t["flag"]).sum())
        print(time.strftime("%H:%M:%S"), kind, e2[kind]["flip_hours"], flush=True)
    pooled = {n: pd.concat(v, ignore_index=True) for n, v in tabs.items()}
    res["E2_faults"] = e2
    res["E2_pooled_flag_given_contamination"] = E.paired_bootstrap(pooled, "flag", "contaminated")
    res["E2_pooled_attr_flag_given_flip"] = E.paired_bootstrap(pooled, "attr_flag", "flip")
    res["E2_pooled_attr_flag_all_exposure"] = E.paired_bootstrap(pooled, "attr_flag", None)
    res["runtime_s"] = time.time() - t0
    json.dump(res, open(OUT / f"external_{source}_{agg}.json", "w"), indent=1, default=float)
    return res


if __name__ == "__main__":
    main(*(sys.argv[1:3] if len(sys.argv) > 2 else ("charted", "median")))
