"""Code audit of the frozen integrity layer on DEVELOPMENT data (validation patients) — protocol §3.

Answers, without touching the final cohort:
  A1  How much of the AI4S accidental-fault coverage comes from range checks alone? (decomposition of
      the danger hours caught by v1 into range / +consistency / other checks / persistence / disagreement)
  A2  Frozen-feed rule: clean-data run-length distribution of identical core vitals; flag rate vs the
      required number of identical hours; how many cells the AI4S frozen_feed corruption FABRICATED
      (filled into hours where nothing had been recorded).
  A3  Persistence: danger hours that occur after the 6-h warning has expired (AI4S faults).
  A4  Blood-pressure consistency checks on unmodified data: rates by hospital and by whether SBP/DBP/MAP
      were all recorded in the same hour.
  A5  Patient boundaries, hour contiguity, ICULOS alignment, causality of integrity.check on
      concatenated vs single-patient frames.
Writes results/study/dev/audit.json.
"""
from __future__ import annotations
import json, sys, time
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT / "study"))
import pipeline, integrity  # noqa: E402
from benchmark_integrity import corrupt  # noqa: E402
import endpoints as E  # noqa: E402
import run_benchmark as RB  # noqa: E402

OUT = ROOT / "results" / "study" / "dev"
ACCIDENTAL = ["temp_fahrenheit", "lab_unit_error", "sensor_artifact", "frozen_feed"]


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    raw = RB.load_raw()
    tr, va, te = RB.cohorts(raw)
    res = {}
    dev_full = raw[raw["patient_id"].isin(va)].sort_values(["patient_id", "hour"]).reset_index(drop=True)
    # ---------------- A5 structure
    g = raw.groupby("patient_id")["hour"]
    res["A5"] = {"patients": int(raw["patient_id"].nunique()),
                 "hour_equals_row_order": bool((g.diff().dropna() == 1).all()),
                 "iculos_minus_hour_constant_within_patient": float(
                     (raw.groupby("patient_id").apply(lambda d: (d["ICULOS"] - d["hour"]).nunique() == 1)).mean()),
                 "patients_iculos_start_gt_1": int((raw.groupby("patient_id")["ICULOS"].min() > 1).sum())}
    one = dev_full[dev_full["patient_id"].isin(dev_full["patient_id"].unique()[:200])].reset_index(drop=True)
    joint = integrity.check(one)
    sep = pd.concat([integrity.check(d.reset_index(drop=True)) for _, d in one.groupby("patient_id", sort=False)],
                    ignore_index=True)
    flags = [c for c in joint.columns if c.startswith("flag_") or c == "input_alert"]
    res["A5"]["boundary_identical"] = bool((joint[flags].to_numpy() == sep[flags].to_numpy()).all())
    log("A5", res["A5"])
    # ---------------- A4 BP consistency on unmodified dev data
    sc_full, _ = pipeline.score(dev_full)
    all3 = dev_full[["SBP", "DBP", "MAP"]].notna().all(axis=1)
    res["A4"] = {"hours": int(len(dev_full)),
                 "inconsistent_hours": int(sc_full["flag_inconsistent"].sum()),
                 "inconsistent_rate_when_all3_recorded": float(sc_full.loc[all3, "flag_inconsistent"].mean()),
                 "dbp_ge_sbp": int((dev_full["DBP"] >= dev_full["SBP"]).sum()),
                 "map_gt_sbp_plus5": int((dev_full["MAP"] > dev_full["SBP"] + 5).sum()),
                 "map_lt_dbp_minus5": int((dev_full["MAP"] < dev_full["DBP"] - 5).sum()),
                 "by_hospital": {h: float(sc_full.loc[(dev_full["hospital"] == h).to_numpy(), "flag_inconsistent"].mean())
                                 for h in ("A", "B")},
                 "share_of_LOW_hours_due_to_inconsistency_only": float(
                     (sc_full["flag_inconsistent"] & ~sc_full["flag_implausible"] & ~sc_full["flag_coordinated_shift"]
                      & (sc_full["trust"] == "LOW")).sum() / max(1, (sc_full["trust"] == "LOW").sum()))}
    log("A4", res["A4"])
    # ---------------- A2 frozen-feed run lengths on unmodified data
    same = np.ones(len(dev_full), bool)
    gp = dev_full.groupby("patient_id", sort=False)
    for c in ["HR", "SBP", "Resp"]:
        same &= (dev_full[c].notna() & (dev_full[c] == gp[c].shift(1))).to_numpy()
    run = pd.Series(same.astype(int))
    blk = (run == 0).groupby(dev_full["patient_id"]).cumsum()
    streak = run.groupby([dev_full["patient_id"], blk]).cumsum()
    res["A2"] = {"clean_rate_identical_hours_ge": {k: float((streak >= k - 1).mean()) for k in range(2, 9)},
                 "clean_hours_flatline_flag": int(sc_full["flag_flatline"].sum())}
    for k in ["HR", "O2Sat", "Resp", "SBP"]:
        s1 = (dev_full[k].notna() & (dev_full[k] == gp[k].shift(1))).astype(int)
        b1 = (s1 == 0).groupby(dev_full["patient_id"]).cumsum()
        st1 = s1.groupby([dev_full["patient_id"], b1]).cumsum()
        res["A2"][f"clean_rate_{k}_identical_ge4h"] = float((st1 >= 3).mean())
    # ---------------- A1/A3 AI4S accidental faults on the development benchmark sample
    bench = RB.sample(raw, va, 1250, 7)
    clean, _ = pipeline.score(bench)
    useful = E.useful_window(bench)
    rng = np.random.default_rng(7)
    a1, a3 = {}, {}
    for kind in ["temp_fahrenheit", "lab_unit_error", "sensor_artifact", "frozen_feed", "masking_attack"]:
        cr, m = corrupt(bench, kind, rng)
        if kind == "frozen_feed":
            core = ["HR", "SBP", "MAP", "DBP", "Resp", "O2Sat", "Temp"]
            fab = (cr.loc[m, core].notna() & bench.loc[m, core].isna()).to_numpy()
            a1["frozen_feed_fabricated_cells"] = int(fab.sum())
            before, after = bench.loc[m, core], cr.loc[m, core]
            unchanged = before.eq(after) | (before.isna() & after.isna())
            a1["frozen_feed_modified_cells"] = int((~unchanged).to_numpy().sum())
        fs, _ = pipeline.score(cr)
        danger = m & E.danger_mask(clean["alert"], fs["alert"], useful)
        d = fs.loc[danger]
        caught = d["trust"] != "HIGH"
        cat = np.select([d["flag_implausible"], d["flag_inconsistent"] | d["flag_discordant"],
                         d["flag_jump"] | d["flag_coordinated_shift"] | d["flag_flatline"] | d["flag_unit_note"],
                         d["input_alert"], d["ens_std"] > integrity.load_cfg()["ens_std_thr"]],
                        ["range", "consistency", "other_checks", "persistence_only", "disagreement_only"], "missed")
        a1[kind] = {"danger_hours": int(danger.sum()), "caught": int(caught.sum()),
                    "by_first_reason": pd.Series(cat).value_counts().to_dict()}
        expo = E.exposure_mask(bench["patient_id"], m, after=48)
        post = expo & ~m & E.danger_mask(clean["alert"], fs["alert"], useful)
        a3[kind] = {"post_window_danger_hours_48h": int(post.sum()),
                    "post_window_danger_silent": int((post & (fs["trust"] == "HIGH").to_numpy()).sum())}
        log(kind, a1[kind], a3[kind])
    res["A1"], res["A3"] = a1, a3
    json.dump(res, open(OUT / "audit.json", "w"), indent=1, default=float)
    return res


if __name__ == "__main__":
    main()
