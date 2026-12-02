"""Blind stress-test benchmark and matched-burden baseline comparison (protocol v1).

    python study/run_benchmark.py dev      # development: validation patients (allowed any time)
    python study/run_benchmark.py final    # final: held-out test patients. Refuses to run unless the
                                           # git tag `protocol-v1` exists and study/, src/, models/ and
                                           # study/protocol_config.json are byte-identical to that tag.

Outputs results/study/<cohort>/benchmark.json (+ per-hour parquet for audit).
"""
from __future__ import annotations
import json, subprocess, sys, time
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "study"))
import pipeline, integrity  # noqa: E402
from train import split_patients  # noqa: E402
import faults, detectors as D, endpoints as E  # noqa: E402
import provenance as P  # noqa: E402

CFG = json.load(open(ROOT / "study" / "protocol_config.json"))
FROZEN_PATHS = ["study", "src", "models"]
# files that define the blind benchmark itself: must be unchanged since the pre-data protocol tag
PREDATA_PATHS = ["study/protocol_config.json", "PROTOCOL.md"]
TIMING_PATHS = ["study/faults.py", "study/endpoints.py", "src/metrics.py", "TIMING_AMENDMENT.md"]
AMEND1_PATHS = ["PROTOCOL_AMENDMENTS.md", "study/provenance.py"]
BASELINES = CFG["baselines"]
FEATS = json.load(open(ROOT / "models" / "config.json"))["features"]


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def _tag_ok(tag, paths):
    r = subprocess.run(["git", "rev-parse", "-q", "--verify", f"refs/tags/{tag}"], cwd=ROOT, capture_output=True)
    if r.returncode != 0:
        sys.exit(f"REFUSING: tag {tag} not found.")
    d = subprocess.run(["git", "diff", "--quiet", tag, "--", *paths], cwd=ROOT)
    if d.returncode != 0:
        sys.exit(f"REFUSING: {paths} changed since tag {tag}.")


def assert_frozen(tag=CFG["freeze_tag"]):
    _tag_ok(CFG["predata_tag"], PREDATA_PATHS)
    _tag_ok("amendment-1", AMEND1_PATHS)
    _tag_ok("amendment-2", TIMING_PATHS)
    r = subprocess.run(["git", "rev-parse", "-q", "--verify", f"refs/tags/{tag}"], cwd=ROOT, capture_output=True)
    if r.returncode != 0:
        sys.exit(f"REFUSING: tag {tag} not found. Freeze the protocol before the final evaluation.")
    d = subprocess.run(["git", "diff", "--quiet", tag, "--", *FROZEN_PATHS], cwd=ROOT)
    u = subprocess.run(["git", "status", "--porcelain", "--", *FROZEN_PATHS], cwd=ROOT, capture_output=True, text=True)
    if d.returncode != 0 or u.stdout.strip():
        sys.exit(f"REFUSING: study/src/models differ from tag {tag}. The final evaluation must use the frozen code.")
    return subprocess.check_output(["git", "rev-parse", f"{tag}^{{commit}}"], cwd=ROOT, text=True).strip()


def load_raw():
    return pd.read_parquet(ROOT / "data" / "processed" / "hourly.parquet")


def cohorts(raw):
    tr, va, te = split_patients(raw)
    shipped_test = set(pd.read_parquet(ROOT / "results" / "test_patients.parquet")["patient_id"])
    assert te == shipped_test, "split does not reproduce the shipped test cohort"
    return tr, va, te


def sample(raw, ids, n_nonseptic, seed):
    rng = np.random.default_rng(seed)
    r = raw[raw["patient_id"].isin(ids)]
    sep = r.groupby("patient_id")["SepsisLabel"].max()
    non = sep[sep == 0].index.to_numpy()
    keep = set(sep[sep == 1].index) | set(rng.choice(non, min(n_nonseptic, len(non)), replace=False))
    return r[r["patient_id"].isin(keep)].sort_values(["patient_id", "hour"]).reset_index(drop=True)


def fit_baselines(train_raw):
    train_raw = train_raw.sort_values(["patient_id", "hour"]).reset_index(drop=True)
    return {"robust_z": D.RobustZ().fit(train_raw), "isolation_forest": D.IForest().fit(train_raw),
            "personal_temporal": D.PersonalTemporal().fit(train_raw)}


def all_methods(raw, scored, icfg, learned, thr):
    """Decisions of every method on one raw frame. `scored` = pipeline output for the same rows."""
    pid, hour = raw["patient_id"], raw["hour"]
    out = {"sepsisshield_v1": D.from_trust(scored["trust"].to_numpy()),
           "range_only": D.range_only(raw, icfg),
           "range_consistency": D.range_consistency(raw, icfg)}
    scores = {k: m.score(raw) for k, m in learned.items()}
    scores["ensemble_disagreement"] = scored["ens_std"].to_numpy()
    for k, s in scores.items():
        if k in thr:
            out[k] = D.apply_thresholds(s, thr[k]["t_w"], thr[k]["t_f"], pid, hour)
    # amendment 1: provenance-aware persistence (v2a, v2b) and the equal-burden fixed-timeout control
    v = P.v2(raw, scored)
    out["sepsisshield_v2a"], out["sepsisshield_v2b"] = v["sepsisshield_v2a"], v["sepsisshield_v2b"]
    if "timeout_K" in thr:
        out["v1_timeout_matched"] = timeout_variant(scored, thr["timeout_K"], icfg)
    return out, scores


def timeout_variant(scored, K, icfg):
    """v1 with the fixed 6-h warning persistence replaced by K hours (all else identical)."""
    low = (scored["trust"] == "LOW").to_numpy()
    red = ((scored["hours_since_flag"] <= K).fillna(False) | scored["flag_flatline"] | scored["flag_discordant"]
           | scored["flag_unit_note"]).to_numpy() | (scored["ens_std"].to_numpy() > icfg["ens_std_thr"])
    return {"withhold": low, "flag": low | red}


def match_thresholds(raw_clean, scored_clean, learned):
    """Fit every score baseline's thresholds on DEVELOPMENT clean hours to the reference burden."""
    ref = D.from_trust(scored_clean["trust"].to_numpy())
    tw, tf = float(ref["withhold"].mean()), float(ref["flag"].mean())
    pid, hour = raw_clean["patient_id"], raw_clean["hour"]
    scores = {k: m.score(raw_clean) for k, m in learned.items()}
    scores["ensemble_disagreement"] = scored_clean["ens_std"].to_numpy()
    thr = {}
    for k, s in scores.items():
        t_w, t_f = D.fit_thresholds(s, pid, hour, tw, tf)
        thr[k] = {"t_w": t_w, "t_f": t_f}
    # amendment 1: choose the fixed timeout K (6..96 h) whose development clean flag rate is closest to v2a's
    v2a = float(P.v2(raw_clean, scored_clean)["sepsisshield_v2a"]["flag"].mean())
    icfg = integrity.load_cfg()
    rates = {K: float(timeout_variant(scored_clean, K, icfg)["flag"].mean()) for K in range(6, 97)}
    K = min(rates, key=lambda k: (abs(rates[k] - v2a), k))
    thr["timeout_K"] = int(K)
    return {"target_withhold": tw, "target_flag": tf, "thresholds": thr,
            "v2a_dev_flag_rate": v2a, "timeout_K": int(K), "timeout_dev_flag_rate": rates[K]}


def curves(scores_fault, scores_clean, danger_by_kind, grid):
    """Operating characteristic: share of danger hours with score above the threshold that gives a
    clean (instantaneous) flag rate q, for q in grid. Thresholds from the same cohort's clean hours."""
    res = {}
    for k in scores_clean:
        thr = [float(np.quantile(scores_clean[k], 1 - q)) for q in grid]
        num = np.zeros(len(grid)); den = 0
        for kind, (s, dmask) in scores_fault[k].items():
            den += int(dmask.sum())
            num += np.array([(s[dmask] > t).sum() for t in thr])
        res[k] = {"clean_rate": grid, "danger_caught": (num / max(den, 1)).tolist(), "n_danger": den}
    return res


def main(cohort: str):
    t0 = time.time()
    meta = {"cohort": cohort, "protocol": CFG["version"] + " + amendments 1 and 2"}
    if cohort == "final":
        meta["frozen_commit"] = assert_frozen()
    out_dir = ROOT / "results" / "study" / cohort
    out_dir.mkdir(parents=True, exist_ok=True)
    raw = load_raw()
    tr, va, te = cohorts(raw)
    icfg = integrity.load_cfg()
    log("fitting baselines on training patients")
    learned = fit_baselines(raw[raw["patient_id"].isin(tr)])
    # thresholds ALWAYS fitted on development (validation) clean data, never on the evaluated cohort
    dev_clean_raw = raw[raw["patient_id"].isin(va)].sort_values(["patient_id", "hour"]).reset_index(drop=True)
    dev_scored, _ = pipeline.score(dev_clean_raw)
    match = match_thresholds(dev_clean_raw, dev_scored, learned)
    meta["matching"] = match
    log("matched burden", match["target_withhold"], match["target_flag"])

    ids = va if cohort == "dev" else te
    c = CFG["cohorts"][cohort]
    # clean burden on the WHOLE evaluated cohort
    full = raw[raw["patient_id"].isin(ids)].sort_values(["patient_id", "hour"]).reset_index(drop=True)
    full_scored = dev_scored if cohort == "dev" else pipeline.score(full)[0]
    full_det, full_scores = all_methods(full, full_scored, icfg, learned, match["thresholds"])
    useful_full = E.useful_window(full)
    meta["clean_burden"] = {k: E.clean_burden(v, full_scored["alert"].to_numpy(), useful_full, len(full))
                            for k, v in full_det.items()}
    meta["clean_cohort"] = {"patients": int(full["patient_id"].nunique()), "hours": int(len(full))}
    meta["clean_cohort"]["alert_hours"] = int(full_scored["alert"].sum())
    meta["clean_reasons_hours"] = {c: int(full_scored[c].sum()) for c in full_scored if c.startswith("flag_")}

    bench = sample(raw, ids, c["n_nonseptic"], c["sample_seed"])
    clean_scored, clean_feats = pipeline.score(bench)
    clean_det, clean_scores = all_methods(bench, clean_scored, icfg, learned, match["thresholds"])
    useful = E.useful_window(bench)
    meta["bench_cohort"] = {"patients": int(bench["patient_id"].nunique()),
                            "septic": int(bench.groupby("patient_id")["SepsisLabel"].max().sum()),
                            "hours": int(len(bench))}
    rng = np.random.default_rng(CFG["fault_seed"])
    per_kind, hour_tables = {}, {}
    scores_fault = {k: {} for k in clean_scores}
    for kind in ["none"] + faults.KINDS:
        fr, mask, modv, win = faults.inject(bench, kind, rng)
        fs, ffeat = pipeline.score(fr)
        cont = P.feature_contamination(clean_feats, ffeat, FEATS)
        assert (fs["patient_id"].to_numpy() == bench["patient_id"].to_numpy()).all()
        det, sc = all_methods(fr, fs, icfg, learned, match["thresholds"])
        danger = E.danger_mask(clean_scored["alert"], fs["alert"], useful)
        flip = clean_scored["alert"].to_numpy() != fs["alert"].to_numpy()
        k_res = {"windows": int(len(win)), "windows_injected": int((win["injected"] > 0).sum()),
                 "modified_values": int(win["injected"].sum()), "methods": {}}
        expo = E.exposure_mask(bench["patient_id"], mask) if kind != "none" else mask
        k_res["exposure_hours"] = int(expo.sum())
        tabs = {}
        for name in det:
            t = E.hour_table(bench["patient_id"], expo, danger, flip, det[name], clean_det[name])
            t["modified"] = mask[expo]
            t["contaminated"] = cont[expo]
            t["suppressed_useful_alert"] = (danger & clean_scored["alert"].to_numpy())[expo]
            tabs[name] = t
            r = {"exposure": E.summarize_hours(t), "modified_only": E.summarize_hours(t[t["modified"]])}
            r["latency"] = E.latency(win[win["injected"] > 0] if kind != "none" else win, det[name], mask, bench["hour"].to_numpy())
            trust_like = np.where(det[name]["flag"], "FLAG", "HIGH")
            r["persistence"] = E.persistence(win, clean_scored["alert"], fs["alert"], useful, trust_like, len(bench), bench["patient_id"])
            tc = t[t["contaminated"]]
            r["contaminated_hours"] = int(len(tc))
            r["contaminated_flag_rate"] = float(tc["flag"].mean()) if len(tc) else float("nan")
            r["contaminated_silent_hours"] = int((~tc["flag"]).sum())
            k_res["methods"][name] = r
        for name, s in sc.items():
            scores_fault[name][kind] = (s, expo & danger)
        per_kind[kind] = k_res
        hour_tables[kind] = tabs
        log(kind, "modified", int(mask.sum()), "exposure", int(expo.sum()), "danger", int((expo & danger).sum()),
            {n: round(k_res["methods"][n]["exposure"]["danger_attr_flag_rate"], 3) for n in det})
    # pooled over the 8 blind fault kinds (negative control excluded)
    pooled = {n: pd.concat([hour_tables[k][n] for k in faults.KINDS], ignore_index=True) for n in hour_tables["none"]}
    stats = {}
    for col, sub in [("attr_flag", "danger"), ("flag", "danger"), ("withhold", "danger"), ("attr_withhold", "danger"),
                     ("attr_flag", "flip"), ("flag", None), ("attr_flag", None)]:
        stats[f"{col}|{sub}"] = E.paired_bootstrap(pooled, col, sub, B=CFG["bootstrap_B"], seed=CFG["bootstrap_seed"])
    # amendment 1 endpoints: contaminated exposure hours flagged; v2a vs equal-burden timeout and v1
    for col, sub in [("flag", "contaminated"), ("flag", "danger"), ("attr_flag", "danger"), ("withhold", "danger")]:
        trio = {k: pooled[k] for k in ("sepsisshield_v2a", "v1_timeout_matched", "sepsisshield_v1", "sepsisshield_v2b")}
        stats[f"amend1:{col}|{sub}"] = E.paired_bootstrap(trio, col, sub, B=CFG["bootstrap_B"], seed=CFG["bootstrap_seed"])
    mod_only = {n: t[t["modified"]].reset_index(drop=True) for n, t in pooled.items()}
    stats["modified_only:attr_flag|danger"] = E.paired_bootstrap(mod_only, "attr_flag", "danger", B=CFG["bootstrap_B"], seed=CFG["bootstrap_seed"])
    primary = stats["attr_flag|danger"]
    comps = {k: v["p_boot"] for k, v in primary["diffs"].items()
             if k.startswith("sepsisshield_v1 - ") and k.split(" - ")[1] in BASELINES}
    primary["holm"] = E.holm(comps)
    stats["flag|suppressed_useful_alert"] = E.paired_bootstrap(
        pooled, "flag", "suppressed_useful_alert", B=CFG["bootstrap_B"], seed=CFG["bootstrap_seed"])
    grid = [0.001, 0.002, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2]
    if cohort == "dev":
        candidates = ("robust_z", "isolation_forest", "personal_temporal", "ensemble_disagreement")
        meta["primary_comparator"] = max(candidates, key=lambda name: primary["methods"][name]["rate"])
    else:
        dev_result = json.loads((ROOT / "results/study/dev/benchmark.json").read_text(encoding="utf-8"))
        meta["primary_comparator"] = dev_result["meta"]["primary_comparator"]
    res = {"meta": meta, "per_kind": per_kind, "pooled": stats,
           "curves": curves(scores_fault, clean_scores, None, grid), "runtime_s": time.time() - t0}
    json.dump(res, open(out_dir / "benchmark.json", "w"), indent=1, default=float)
    pd.concat({k: pd.concat(v, names=["method"]) for k, v in hour_tables.items()}, names=["kind"]).reset_index(
        level=[0, 1]).to_parquet(out_dir / "hour_tables.parquet")
    log("done", round(time.time() - t0), "s")
    return res


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "dev")
